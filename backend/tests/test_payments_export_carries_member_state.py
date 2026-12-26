"""The payments sheet can tell a live customer from a departed one.

It carried the payment's own status and nothing about the member, so a support lookup or a
client handover could not answer "is this person still a member". Two columns: the raw
member status and the derived member_state, the same answer every screen reads.
"""
from __future__ import annotations

import csv
import io
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("payments-export-member-state")
os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce",
                  ADMIN_KEY="dev-admin-key-payments-export",
                  TSAP_AUTH_SECRET="isolated-payments-export-secret-" + "x" * 32)
from fastapi.testclient import TestClient  # noqa: E402

import hardening  # noqa: E402
import main as M  # noqa: E402

CLIENT = TestClient(M.app, raise_server_exceptions=False)
ADMIN = {"X-Admin-Key": hardening.ADMIN_KEY}


def _member(tsap_id: str, **fields) -> dict:
    record = {"tsap_id": tsap_id, "full_name": "Synthetic " + tsap_id, "phone": "90000005" + tsap_id[-2:],
              "gender": "Bride", "status": "pending", "is_approved": False}
    record.update(fields)
    return record


@pytest.fixture
def store():
    users = [
        _member("MV-PAY-DEPARTED", status="deleted", account_closed=True, erasure_state="pending"),
        _member("MV-PAY-BANNED", status="banned"),
        _member("MV-PAY-PENDING", status="pending"),
        _member("MV-PAY-ACTIVE", status="approved", is_approved=True),
    ]
    payments = [{"order_id": "ORD-%d" % i, "tsap_id": u["tsap_id"], "plan": "S_99", "amount": 99,
                 "status": "paid", "utr": "UTR%d" % i, "at": "2026-12-22T10:00:00"}
                for i, u in enumerate(users)]
    payments.append({"order_id": "ORD-NOMEMBER", "tsap_id": "MV-PAY-MISSING", "plan": "S_99",
                     "amount": 99, "status": "paid", "utr": "UTR9", "at": "2026-12-22T10:00:00"})
    ub, pb = list(M.DB_USERS), list(M.DB_PAYMENTS)
    M.DB_USERS[:] = users
    M.DB_PAYMENTS[:] = payments
    M._reindex_users()
    yield
    M.DB_USERS[:] = ub
    M.DB_PAYMENTS[:] = pb
    M._reindex_users()


def test_the_payments_sheet_names_the_members_state(store):
    r = CLIENT.get("/api/admin/export/payments.csv", headers=ADMIN)
    assert r.status_code == 200, r.text
    rows = list(csv.DictReader(io.StringIO(r.text.lstrip("\ufeff"))))
    header = rows[0].keys()
    print("header:", list(header))
    assert "member_status" in header and "member_state" in header
    by_order = {row["order_id"]: row for row in rows}
    assert by_order["ORD-0"]["member_state"] == "departed"
    assert by_order["ORD-0"]["member_status"] == "deleted"
    assert by_order["ORD-1"]["member_state"] == "banned"
    assert by_order["ORD-2"]["member_state"] == "pending"
    assert by_order["ORD-3"]["member_state"] == "active"
    # A payment whose member is not on file says so instead of reading as live.
    assert by_order["ORD-NOMEMBER"]["member_state"] == "unknown"
    # The payment's own status column is untouched.
    assert by_order["ORD-0"]["status"] == "paid"
