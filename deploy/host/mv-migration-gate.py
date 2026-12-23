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
import json
import os
import sqlite3
import sys
from pathlib import Path


def fail(lines):
    for line in lines:
        print("REFUSED: " + line)
    return 3


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--migrations-dir", required=True, help="the release backend/migrations directory")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--state-dir", default=os.environ.get("MANA_VIVAHA_STATE_DIR", ""))
    ap.add_argument("--store", default=os.environ.get("TSAP_DB_FILE", ""))
    args = ap.parse_args(argv[1:])

    mpath = Path(args.manifest)
    if not mpath.is_file():
        return fail(["no manifest at %s, so no migration store can be checked" % mpath])
    try:
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return fail(["the manifest at %s cannot be parsed (%s)" % (mpath, exc)])

    entries = {Path(e.get("file", "")).name: e for e in manifest.get("migrations") or []}
    mdir = Path(args.migrations_dir)
    if not mdir.is_dir():
        return fail(["no migrations directory at %s, so the release migrations cannot be listed" % mdir])
    carried = sorted(p.name for p in mdir.iterdir() if p.is_file() and not p.name.startswith("."))

    identity_versions, identity_why = None, ""
    if args.state_dir:
        db = Path(args.state_dir) / "identity_phase2.sqlite3"
        if db.is_file():
            try:
                con = sqlite3.connect("file:%s?mode=ro" % db, uri=True)
                identity_versions = {str(r[0]) for r in con.execute("SELECT version FROM schema_migrations")}
                con.close()
            except Exception as exc:  # noqa: BLE001
                identity_why = "identity ledger unreadable (%s)" % exc
        else:
            identity_why = "no identity database at %s" % db
    else:
        identity_why = "no state directory given or in the environment"

    json_versions, json_why = None, ""
    if args.store:
        ledger = Path(args.store).with_name("member_store_migrations.json")
        if ledger.is_file():
            try:
                json_versions = {str(v) for v in json.loads(ledger.read_text(encoding="utf-8")).get("applied", [])}
            except Exception as exc:  # noqa: BLE001
                json_why = "member-store ledger unreadable (%s)" % exc
        else:
            json_versions = set()
    else:
        json_why = "no member store given or in the environment"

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
        return fail(problems)
    print("PASS: %d migration file(s) in the release, every one recorded or exempt with a reason" % len(carried))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
