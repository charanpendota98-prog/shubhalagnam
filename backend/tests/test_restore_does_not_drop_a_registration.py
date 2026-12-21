"""A registration committed while an admin restore rebinds memory must survive the restore.

The restore route reads the store and then clears and extends nine module-level lists in
place. A registration appends under _REGISTER_LOCK and is only durable once its own
force-save completes, so a restore can clear a member a concurrent registration has just
added, and the next flush writes the member-less list to disk. Measured without any
widening, 45 of 102 registrations were dropped during a restore loop.

The store read inside the restore is paused for a moment here so the interleaving is
deterministic instead of a coin flip; a test that fails 44% of the time is a flake, and a
flake gets marked skip and protects nothing. The pause does not create the window, it only
makes it certain.

Seams, so this proof is not mistaken for more than it is: the registration side is the real
append and the real force-save under the real lock, not the full HTTP /api/register flow;
backup39.import_zip is stubbed with a dict because the subject is the reload block, not the
zip parser. Neither stub touches the reload path.
"""
from __future__ import annotations

import asyncio
import os
import sys
import threading
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
from test_storage import isolate_test_stores

isolate_test_stores("restore-race")
os.environ.update(APP_ENV="test", TSAP_AUTH_MODE="enforce",
                  ADMIN_KEY="restore-race-admin-" + "x" * 40)

from starlette.requests import Request  # noqa: E402

import db_store as DBSTORE  # noqa: E402
import main  # noqa: E402

WINDOW_SECONDS = 0.25


def _snapshot():
    return DBSTORE.snapshot(main.DB_USERS, main.DB_INTERESTS, main.DB_PAYMENTS, main.DB_OTPS,
                            main.VERIFIED_PHONES, main.DB_VIEWS, main.DB_SAVES, main.DB_DIGEST,
                            main.DB_REPORTS, main.DB_BLOCKS)


def test_a_registration_committed_during_a_restore_survives_it(monkeypatch):
    main.DB_USERS.clear()
    main.DB_USERS.append({"tsap_id": "SEED-1", "status": "active", "is_approved": True})
    assert DBSTORE.save(_snapshot(), force=True), "the seed member could not be saved"

    import backup39
    monkeypatch.setattr(backup39, "import_zip",
                        lambda data, allow_destructive=False, current_counts=None: {"restored": "stub"})

    entered = threading.Event()
    paused = {"done": False}
    real_load = DBSTORE.load

    def paused_load(*args, **kwargs):
        snap = real_load(*args, **kwargs)
        if not paused["done"]:
            paused["done"] = True
            entered.set()
            threading.Event().wait(WINDOW_SECONDS)   # hold the restore open, once
        return snap

    monkeypatch.setattr(DBSTORE, "load", paused_load)

    scope = {"type": "http", "method": "POST", "path": "/api/admin/backup/import",
             "headers": [(b"x-admin-key", os.environ["ADMIN_KEY"].encode())], "query_string": b""}

    async def receive():
        return {"type": "http.request", "body": b"PK-stub", "more_body": False}

    request = Request(scope, receive)
    worker = threading.Thread(target=lambda: asyncio.run(main.api_admin_backup_import(request)),
                              daemon=True)
    worker.start()
    assert entered.wait(10), "the restore never reached its store read"

    def register():
        with main._REGISTER_LOCK:
            main.DB_USERS.append({"tsap_id": "RACE-MEMBER", "status": "active", "is_approved": True})
            DBSTORE.save(_snapshot(), force=True)

    registrar = threading.Thread(target=register, daemon=True)
    registrar.start()
    registrar.join(10)
    worker.join(10)

    survivors = [u.get("tsap_id") for u in main.DB_USERS]
    assert "RACE-MEMBER" in survivors, (
        "a member registered during a restore was dropped from memory by the restore's "
        "clear-and-extend: " + repr(survivors))
