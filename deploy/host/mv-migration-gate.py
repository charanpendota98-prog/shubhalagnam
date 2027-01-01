#!/usr/bin/env python3
"""Refuse a flip when the release carries a migration its store has not recorded.

WHAT THIS IS FOR: nothing in the deploy path runs migrations, so a migration can be in the release,
absent from the store ledger, and nobody notices. The gap is not that migrations cannot be applied,
it is that nobody knows which are applied. So this refuses the flip and names the migration, and a
person decides. It never runs a migration: a schema change that reaches a live database because a
build was green is a bigger decision than a gate is allowed to make.

READ-ONLY. Both ledgers are opened read-only (sqlite mode=ro, JSON read).

EXIT: 0 everything recorded or exempt; 3 refused, one line per problem. There is no third code: a
missing manifest, a missing migrations directory and an unreadable ledger are all refusals and all
exit 3, because a gate that cannot see its subject must not pass and must not be distinguishable
from a gate that saw a problem.

WHAT A REFUSAL MEANS INSIDE A FLIP: the gate runs after the cold-tree identity check and before the
static preflight, so it is reached before the new colour starts and long before the old backend is
stopped. A refusal at "migration gate:" therefore means this gate did its job with the old colour
still serving: the new colour never started and Caddy was never touched. Anything that refuses at a
later line is a different refusal and should be read as one.

WHERE IT RUNS: early in mv-flip.sh, before the new colour is started and long before the old backend
is stopped, so a refusal costs nothing public.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from pathlib import Path


def fail(lines):
    for line in lines:
        print("REFUSED: " + line)
    return 3


def write_record(args, manifest_sha, notes, problems, code):
    """A refusal that scrolls past is how the earlier flip-refusal defect stayed invisible."""
    if not args.record_dir:
        return ""
    from datetime import datetime, timezone
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    record = {
        "at": stamp,
        "exit_code": code,
        "verdict": "pass" if code == 0 else "refuse",
        "release_sha": args.release_sha or None,
        "migrations_dir": str(args.migrations_dir),
        "manifest": str(args.manifest),
        "manifest_sha256": manifest_sha,
        "state_dir": args.state_dir or None,
        "store": args.store or None,
        "ok": notes,
        "refused": problems,
    }
    try:
        import subprocess, tempfile
        d = Path(args.record_dir)
        body = json.dumps(record, indent=2) + "\n"
        # /var/lib/manavivaha/reports is 0700 root:root, so the caller cannot write it and the
        # record silently did not land. Write through privilege; a record that does not land is
        # how a gate reads as passed with no evidence.
        subprocess.run(["sudo", "-n", "mkdir", "-p", str(d)], capture_output=True, text=True, timeout=60)
        path = d / ("migration-gate-%s.json" % stamp)
        for target in (path, d / "migration-gate-latest.json"):
            tmp = tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json", delete=False)
            tmp.write(body)
            tmp.close()
            r = subprocess.run(["sudo", "-n", "install", "-o", "root", "-g", "root", "-m", "644",
                                tmp.name, str(target)], capture_output=True, text=True, timeout=60)
            os.unlink(tmp.name)
            if r.returncode != 0:
                tail = (r.stderr or "").strip().splitlines()[-1:] or ["install failed"]
                raise RuntimeError(tail[0])
        return str(path)
    except Exception as exc:  # noqa: BLE001
        print("WARN could not write the gate record to %s (%s)" % (args.record_dir, exc))
        return ""


def _exists_as_app_user(path):
    import subprocess
    p = Path(path)
    try:
        if p.is_file():
            return True
    except OSError:
        pass
    return subprocess.run(["sudo", "-n", "-u", "manavivaha", "test", "-e", str(p)],
                          capture_output=True, text=True, timeout=30).returncode == 0


def _ledger_rows_as_app_user(db):
    import subprocess, json as _json
    code = ("import sqlite3,sys,json;"
            "con=sqlite3.connect('file:'+sys.argv[1]+'?mode=ro',uri=True);"
            "print(json.dumps([str(r[0]) for r in con.execute('SELECT version FROM schema_migrations').fetchall()]))")
    r = subprocess.run(["sudo", "-n", "-u", "manavivaha", "python3", "-c", code, str(db)],
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        tail = (r.stderr or "").strip().splitlines()[-1:] or ["no stderr"]
        raise RuntimeError(tail[0])
    return set(_json.loads((r.stdout or "[]").strip() or "[]"))


def _json_ledger_as_app_user(path):
    import subprocess, json as _json
    r = subprocess.run(["sudo", "-n", "-u", "manavivaha", "cat", str(path)],
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        tail = (r.stderr or "").strip().splitlines()[-1:] or ["no stderr"]
        raise RuntimeError(tail[0])
    return {str(v) for v in (_json.loads(r.stdout or "{}").get("applied") or [])}

def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--migrations-dir", required=True, help="the release backend/migrations directory")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--state-dir", default=os.environ.get("MANA_VIVAHA_STATE_DIR", ""))
    ap.add_argument("--store", default=os.environ.get("TSAP_DB_FILE", ""))
    ap.add_argument("--record-dir", default="", help="write a record of this run here, pass or refuse")
    ap.add_argument("--release-sha", default="", help="the release this gate is checking, for the record")
    args = ap.parse_args(argv[1:])

    manifest_sha = ""
    mpath = Path(args.manifest)
    if not mpath.is_file():
        problems = ["no manifest at %s, so no migration store can be checked" % mpath]
        write_record(args, "", [], problems, 3)
        return fail(problems)
    try:
        raw_manifest = mpath.read_bytes()
        manifest_sha = hashlib.sha256(raw_manifest).hexdigest()
        manifest = json.loads(raw_manifest.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        problems = ["the manifest at %s cannot be parsed (%s)" % (mpath, exc)]
        write_record(args, manifest_sha, [], problems, 3)
        return fail(problems)

    entries = {Path(e.get("file", "")).name: e for e in manifest.get("migrations") or []}
    mdir = Path(args.migrations_dir)
    if not mdir.is_dir():
        problems = ["no migrations directory at %s, so the release migrations cannot be listed" % mdir]
        write_record(args, manifest_sha, [], problems, 3)
        return fail(problems)
    carried = sorted(p.name for p in mdir.iterdir() if p.is_file() and not p.name.startswith("."))

    identity_versions, identity_why = None, ""
    if args.state_dir:
        db = Path(args.state_dir) / "identity_phase2.sqlite3"
        # A ledger the gate cannot even stat is a refusal, not a traceback: the flip treats a crash
        # as a refusal either way, but a reader should get a sentence that names the reason.
        try:
            present = _exists_as_app_user(db)
        except OSError as exc:
            present = False
            identity_why = "identity ledger cannot be read (%s)" % exc
        if present:
            try:
                con = sqlite3.connect("file:%s?mode=ro" % db, uri=True)
                identity_versions = {str(r[0]) for r in con.execute("SELECT version FROM schema_migrations")}
                con.close()
            except Exception as exc:  # noqa: BLE001
                try:
                    identity_versions = _ledger_rows_as_app_user(db)
                except Exception as exc2:  # noqa: BLE001
                    identity_why = "identity ledger unreadable (%s; as app user: %s)" % (exc, exc2)
        elif not identity_why:
            identity_why = "no identity database at %s" % db
    else:
        identity_why = "no state directory given or in the environment"

    # Three states, kept distinct on purpose: a ledger present and readable, a ledger absent (which
    # means nothing is recorded, not that the check failed), and a ledger that cannot be read (which
    # is a refusal). Conflating absent with unreadable is how a gate passes a store it never saw.
    json_versions, json_why = set(), ""
    if not args.store:
        json_versions, json_why = None, "no member store given or in the environment"
    else:
        ledger = Path(args.store).with_name("member_store_migrations.json")
        try:
            present = _exists_as_app_user(ledger)
        except OSError as exc:
            present, json_versions = False, None
            json_why = "member-store ledger cannot be read (%s)" % exc
        if present:
            try:
                json_versions = {str(v) for v in json.loads(ledger.read_text(encoding="utf-8")).get("applied", [])}
            except Exception as exc:  # noqa: BLE001
                try:
                    json_versions = _json_ledger_as_app_user(ledger)
                except Exception as exc2:  # noqa: BLE001
                    json_versions, json_why = None, "member-store ledger unreadable (%s; as app user: %s)" % (exc, exc2)

    problems, notes = [], []
    for name in carried:
        entry = entries.get(name)
        version = Path(name).stem
        if entry is None:
            problems.append("%s is in the release but not in the manifest, so no store is named for it" % name)
            continue
        store = entry.get("store")
        if store == "identity_sqlite":
            if identity_versions is None:
                problems.append("%s applies to identity_sqlite, but %s" % (name, identity_why or "the ledger cannot be read"))
            elif version in identity_versions:
                notes.append("%s recorded in schema_migrations" % name)
            elif entry.get("additive_safe"):
                if not str(entry.get("reason") or "").strip():
                    problems.append("%s is marked additive_safe with no reason, and a marker without a reason is not a decision" % name)
                else:
                    notes.append("%s NOT recorded, exempt: %s" % (name, entry["reason"][:120]))
            else:
                problems.append("%s is not recorded in schema_migrations (applied: %s)" % (name, sorted(identity_versions) or "none"))
        elif store == "member_store_json":
            if json_versions is None:
                problems.append("%s applies to member_store_json, but %s" % (name, json_why or "the ledger cannot be read"))
            elif version in json_versions:
                notes.append("%s recorded in the member-store ledger" % name)
            elif entry.get("additive_safe"):
                if not str(entry.get("reason") or "").strip():
                    problems.append("%s is marked additive_safe with no reason, and a marker without a reason is not a decision" % name)
                else:
                    notes.append("%s NOT recorded, exempt: %s" % (name, entry["reason"][:120]))
            else:
                problems.append("%s is not recorded in the member-store ledger (applied: %s)" % (name, sorted(json_versions) or "none"))
        else:
            problems.append("%s names store %r, which this gate does not know" % (name, store))

    for line in notes:
        print("ok: " + line)
    if problems:
        write_record(args, manifest_sha, notes, problems, 3)
        return fail(problems)
    print("PASS: %d migration file(s) in the release, every one recorded or exempt with a reason" % len(carried))
    write_record(args, manifest_sha, notes, [], 0)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
