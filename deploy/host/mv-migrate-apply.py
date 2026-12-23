#!/usr/bin/env python3
"""Apply a release's migrations to the store, BEFORE the new colour takes traffic.

Called from mv-flip.sh between the cold-tree identity check and the migration gate, so a
failure here happens while the old colour is still serving: nothing started, nothing
stopped, Caddy untouched.

WHAT THIS DOES AND WHY IT IS NOT A SECOND GATE
  The gate (mv-migration-gate.py) refuses a flip when a migration the release carries is
  not RECORDED. Applying is what records it, so the apply has to run first; the gate then
  runs after it and proves the recording actually happened on the real store. The gate's
  logic is untouched and its position is the only thing that moved.

IDEMPOTENCY, MEASURED RATHER THAN ASSUMED (2026-12-23)
  The application is the runner: identity_repo.ensure_schema() executes
  <release>/backend/migrations/001_phase2_identity.sql and records it;
  enterprise_sql.ensure_enterprise_schema() does the same for 002. Both DDL files are
  CREATE TABLE/INDEX IF NOT EXISTS. Run against an empty state dir: 40 objects, both rows.
  Run again on the same dir: identical schema, applied_at unchanged. Production's schema is
  identical to a fresh apply, so a run against production today is a provable no-op.

THE INTERPRETER IS NOT NEGOTIABLE
  The apply must use the release's own venv python, read from the release's run-api.sh.
  System python3 CANNOT import enterprise_sql at all: it does `from PIL import Image` at
  module level, so the obvious `python3 -c ...` fails on every flip. Do not "simplify" this
  back to python3.

WHAT IT REFUSES
  An unrecorded migration the manifest does not classify additive_safe. Applying DDL while
  the old colour serves is safe for additive migrations and unsafe for destructive ones, so
  a destructive one is refused here by name, with the old colour serving, rather than
  happening inside a flip. A migration with no manifest entry at all is also refused: an
  unknown store is not a safe store.

  It also refuses when the post-apply re-read shows a required migration STILL unrecorded.
  That is the case where the release carries a migration its own code does not know how to
  apply, and it must stop the flip rather than let the gate catch it later with a worse
  message.

WHAT IT DOES NOT DO
  It does not apply a member-store JSON migration (003 and its successors): those keep their
  own explicit runner, and the manifest exempts the ones that are safe to leave unapplied.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import subprocess
import tempfile
import sys
from datetime import datetime, timezone

IDENTITY_DB_NAME = "identity_phase2.sqlite3"
MEMBER_LEDGER_NAME = "member_store_migrations.json"


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def say(msg: str) -> None:
    print(msg, flush=True)


def read_env_file(path: str) -> dict:
    """KEY=VALUE lines, no expansion, no eval. Quotes around a value are stripped.

    An env file we cannot read is not fatal: it carries APP_ENV and TSAP_AUTH_MODE, while the
    store this step writes is forced from the flip's own arguments. The release's run-api.env is
    0600 and owned by the app user, so a flip run by anyone else would otherwise fail here for a
    reason that has nothing to do with migrations.
    """
    env = {}
    try:
        fh = open(path, "r", encoding="utf-8", errors="replace")
    except OSError:
        return env
    with fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"'):
                v = v[1:-1]
            if k:
                env[k] = v
    return env


def interpreter_for(release_root: str) -> str:
    """The python the release itself runs: the exec line of its launcher, else MV_VENV_PY."""
    launcher = os.path.join(release_root, "run-api.sh")
    if os.path.exists(launcher):
        with open(launcher, "r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                m = re.match(r"^\s*exec\s+(\S+)\s", line)
                if m:
                    return m.group(1)
    return os.environ.get("MV_VENV_PY", "")


def _ledger_rows_direct(db: str):
    con = sqlite3.connect("file:%s?mode=ro" % db, uri=True)
    try:
        return [str(r[0]) for r in con.execute("SELECT version FROM schema_migrations").fetchall()]
    finally:
        con.close()


def _ledger_rows_as_app_user(db: str):
    """The store is 0600 and owned by the app user. Whoever runs the flip may be neither that
    user nor root, so the read is retried as the app user rather than reported as a missing
    ledger. A ledger we cannot read is not an empty ledger."""
    code = (
        "import sqlite3,sys,json;"
        "con=sqlite3.connect('file:'+sys.argv[1]+'?mode=ro',uri=True);"
        "print(json.dumps([str(r[0]) for r in con.execute('SELECT version FROM schema_migrations').fetchall()]))"
    )
    r = subprocess.run(["sudo", "-n", "-u", "manavivaha", "python3", "-c", code, db],
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        tail = (r.stderr or "").strip().splitlines()[-1:] or ["no stderr"]
        raise SystemExit("migrate-apply: cannot read schema_migrations in %s even as the app user: %s"
                         % (db, tail[0]))
    return json.loads((r.stdout or "[]").strip() or "[]")


def _exists_as_app_user(path: str) -> bool:
    """A caller that cannot stat inside a 0700 store directory sees a ledger that EXISTS as
    absent. Ask the app user, who owns it, before calling a ledger absent."""
    try:
        if os.path.exists(path):
            return True
    except OSError:
        pass
    r = subprocess.run(["sudo", "-n", "-u", "manavivaha", "test", "-e", path],
                       capture_output=True, text=True, timeout=30)
    return r.returncode == 0

def recorded_versions(state_dir: str, store_path: str) -> dict:
    """{'identity_sqlite': set(...), 'member_store_json': set(...)} — absent ledger = empty."""
    out = {"identity_sqlite": set(), "member_store_json": set()}
    db = os.path.join(state_dir, IDENTITY_DB_NAME)
    if _exists_as_app_user(db):
        try:
            out["identity_sqlite"] = set(_ledger_rows_direct(db))
        except sqlite3.Error:
            try:
                out["identity_sqlite"] = set(_ledger_rows_as_app_user(db))
            except (OSError, subprocess.SubprocessError, ValueError) as exc:
                raise SystemExit("migrate-apply: cannot read schema_migrations in %s: %s" % (db, exc))
    ledger = os.path.join(os.path.dirname(store_path) or ".", MEMBER_LEDGER_NAME)
    if _exists_as_app_user(ledger):
        try:
            with open(ledger, "r", encoding="utf-8") as fh:
                out["member_store_json"] = {str(v) for v in (json.load(fh).get("applied") or [])}
        except OSError:
            # 0600 app-user file: read it through privilege rather than calling it unreadable.
            r = subprocess.run(["sudo", "-n", "-u", "manavivaha", "cat", ledger],
                               capture_output=True, text=True, timeout=60)
            if r.returncode != 0:
                tail = (r.stderr or "").strip().splitlines()[-1:] or ["no stderr"]
                raise SystemExit("migrate-apply: cannot read %s even as the app user: %s" % (ledger, tail[0]))
            out["member_store_json"] = {str(v) for v in (json.loads(r.stdout or "{}").get("applied") or [])}
        except ValueError as exc:
            raise SystemExit("migrate-apply: cannot parse %s: %s" % (ledger, exc))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--release-root", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--state-dir", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--record-dir", default="")
    ap.add_argument("--release-sha", default="")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    migrations_dir = os.path.join(a.release_root, "backend", "migrations")
    if not os.path.isdir(migrations_dir):
        say("migrate-apply: no migrations directory at %s -> cannot see what to apply" % migrations_dir)
        return 2
    try:
        with open(a.manifest, "r", encoding="utf-8") as fh:
            manifest = json.load(fh)
    except (OSError, ValueError) as exc:
        say("migrate-apply: cannot read manifest %s: %s" % (a.manifest, exc))
        return 2

    entries = {}
    for m in manifest.get("migrations") or []:
        f = str(m.get("file") or "")
        entries[os.path.basename(f)] = m

    files = sorted(f for f in os.listdir(migrations_dir) if f.endswith((".sql", ".py")))
    if not files:
        say("migrate-apply: the release carries no migrations -> nothing to apply")
        return 0

    try:
        recorded = recorded_versions(a.state_dir, a.store)
    except SystemExit as exc:
        say(str(exc))
        return 2

    refused = []
    to_apply = []
    for f in files:
        version = os.path.splitext(f)[0]
        entry = entries.get(f)
        if entry is None:
            refused.append((version, "no manifest entry, so its store is unknown"))
            continue
        store = str(entry.get("store") or "")
        if store not in recorded:
            refused.append((version, "manifest names store %r, which this step cannot read" % store))
            continue
        if version in recorded[store]:
            continue
        if entry.get("additive_safe") is not True:
            refused.append((version, "not recorded and not classified additive_safe; applying it "
                                     "while the old colour serves is the case this step must not decide"))
            continue
        if store == "identity_sqlite":
            to_apply.append(version)
        else:
            say("migrate-apply: %s is unrecorded in %s and marked additive_safe; left to its own "
                "runner by design, this step does not apply it" % (version, store))

    if refused:
        for version, why in refused:
            say("migrate-apply: REFUSED %s: %s" % (version, why))
        record(a, "refuse", [v for v, _ in refused], [w for _, w in refused])
        return 2

    if not to_apply:
        say("migrate-apply: every migration the release carries is recorded or exempt -> nothing to apply")
        record(a, "pass", [], [])
        return 0

    py = interpreter_for(a.release_root)
    if not py or not os.path.exists(py):
        say("migrate-apply: cannot name the release interpreter (run-api.sh exec line / MV_VENV_PY): %r" % py)
        record(a, "refuse", to_apply, ["no usable interpreter"])
        return 2

    rel_env = read_env_file(os.path.join(a.release_root, "run-api.env"))
    # A short allowlist, and deliberately no secrets: the apply needs to know WHICH store to
    # write and nothing else, and a secret passed on a command line is a secret in a process
    # listing. Nothing in the DDL path authenticates.
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin")}
    for k in ("APP_ENV", "TSAP_AUTH_MODE"):
        if rel_env.get(k):
            env[k] = rel_env[k]
    # The store this flip writes is the one the new colour will read, not whatever the env
    # file may have carried from the previous release.
    env["MANA_VIVAHA_STATE_DIR"] = a.state_dir
    env["TSAP_DB_FILE"] = a.store
    env["MANA_VIVAHA_IDENTITY_DB"] = os.path.join(a.state_dir, IDENTITY_DB_NAME)
    env["PYTHONPATH"] = os.path.join(a.release_root, "backend")

    if a.dry_run:
        say("migrate-apply: DRY RUN would apply %s with %s" % (",".join(to_apply), py))
        return 0

    cmd = ["sudo", "-n", "-u", "manavivaha", "env"]
    cmd += ["%s=%s" % (k, v) for k, v in sorted(env.items())]
    cmd += [py, "-c", "import enterprise_sql as E; print('applied ->', E.ensure_enterprise_schema())"]
    say("migrate-apply: applying %s with %s" % (",".join(to_apply), py))
    try:
        r = subprocess.run(cmd, cwd=a.release_root, capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.SubprocessError) as exc:
        say("migrate-apply: the apply could not run: %s" % exc)
        record(a, "refuse", to_apply, ["apply could not run: %s" % exc])
        return 2
    out = (r.stdout or "").strip().splitlines()
    err = (r.stderr or "").strip().splitlines()
    for line in out[-3:]:
        say("migrate-apply: " + line)
    if r.returncode != 0:
        for line in err[-6:]:
            say("migrate-apply: " + line)
        say("migrate-apply: the apply FAILED (exit %d) -> nothing started, old colour serving, Caddy untouched" % r.returncode)
        record(a, "refuse", to_apply, ["apply exited %d" % r.returncode])
        return 2

    # Post-condition: what was supposed to be recorded now is. A migration the release's own
    # code does not know how to apply must stop the flip here, not pass silently.
    after = recorded_versions(a.state_dir, a.store)
    still = [v for v in to_apply if v not in after["identity_sqlite"]]
    if still:
        say("migrate-apply: still unrecorded after the apply: %s -> the release carries a migration "
            "its own code does not apply; nothing started, old colour serving, Caddy untouched" % ",".join(still))
        record(a, "refuse", still, ["still unrecorded after apply"])
        return 2

    say("migrate-apply: applied and recorded %s" % ",".join(to_apply))
    record(a, "pass", to_apply, [])
    return 0


def record(a, verdict: str, versions, reasons) -> None:
    if not a.record_dir:
        return
    path = os.path.join(a.record_dir, "migration-apply-latest.json")
    body = {
        "at": now_iso().replace("-", "").replace(":", ""),
        "verdict": verdict,
        "release_sha": a.release_sha,
        "release_root": a.release_root,
        "manifest": a.manifest,
        "state_dir": a.state_dir,
        "store": a.store,
        "applied": list(versions),
        "reasons": list(reasons),
    }
    # The record directory is root-only (0700 root:root) by design, so the flip user cannot write
    # it. A record that silently fails to land is why a flip could not name what it applied, so the
    # write goes through privilege - and a failure still says so rather than looking like success.
    tmp = None
    try:
        tmp = tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json", delete=False)
        json.dump(body, tmp, indent=2)
        tmp.write("\n")
        tmp.close()
        r = subprocess.run(["sudo", "-n", "install", "-o", "root", "-g", "root", "-m", "644",
                            tmp.name, path], capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            tail = (r.stderr or "").strip().splitlines()[-1:] or ["no stderr"]
            say("migrate-apply: could not write the record to %s: %s" % (path, tail[0]))
    except OSError as exc:
        say("migrate-apply: could not write the record to %s: %s" % (path, exc))
    finally:
        if tmp is not None:
            try:
                os.unlink(tmp.name)
            except OSError:
                pass


if __name__ == "__main__":
    sys.exit(main())
