"""A closed record is out of the lists staff act on, and labelled where it stays.

Seven staff views disagreed about a member who has left. The lead sheet carried their
phone number, the review queue offered approve and reject on a record that no longer
exists, and the export that answers a support lookup could not say which rows those
were. The decision recorded for this work is one rule: a list you ACT on excludes closed
records, and a record you KEEP labels them. Excluding from a call sheet protects a person
who left; excluding from an export loses history nobody can recover.

The label is one derived word, `member_state`, rather than the raw status string,
because the row a caller received carried only `is_approved` and `is_banned` - and a
departed member, a banned member and a member awaiting review are false/false on both.
Three states, one payload. The raw status is not a substitute either: it carries eight
values, and "deleted" does not say whether the erasure is pending or done.

`married_fixed` is NOT closed. That member is live and the status is a real state, which
is why the narrower predicate is used instead of `_is_approved_profile`: candidate
selection rejects married_fixed, banned and pending as well, and this work must keep all
three.

Isolated stores, synthetic records only.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("closed-members-admin-views")
os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce",
                  ADMIN_KEY="dev-admin-key-closed-members",
                  TSAP_AUTH_SECRET="isolated-closed-members-secret-" + "x" * 32)
from fastapi.testclient import TestClient  # noqa: E402

import control_auth as CA  # noqa: E402
import hardening  # noqa: E402
import main as M  # noqa: E402

CLIENT = TestClient(M.app, raise_server_exceptions=False)
ADMIN = {"X-Admin-Key": hardening.ADMIN_KEY}
OWNER_PASSWORD = "SyntheticOwnerClosed2026!"

os.environ["CONTROL_ACCOUNTS_JSON"] = json.dumps(
    {"owner": {"username": "owner", "password_hash": CA.password_hash(OWNER_PASSWORD)}})

# One unique community so the demand matrix can be read as a whole number rather
# than a difference between two runs.
DEPARTED_CASTE = "Synthetic Departed Caste"
MARRIED_CASTE = "Synthetic Married Caste"
BANNED_CASTE = "Synthetic Banned Caste"

DEPARTED = "MV-CLOSED-DEPARTED"
ERASED = "MV-CLOSED-ERASED"
BANNED = "MV-CLOSED-BANNED"
PENDING = "MV-CLOSED-PENDING"
ACTIVE = "MV-CLOSED-ACTIVE"
MARRIED = "MV-CLOSED-MARRIED"
DEPARTED_PHONE = "9000000191"


def _member(tsap_id: str, phone: str, **fields) -> dict:
    record = {"tsap_id": tsap_id, "full_name": "Synthetic " + tsap_id, "phone": phone,
              "gender": "Bride", "age": 27, "district": "Nalgonda", "state": "TS",
              "caste": "Reddy", "religion": "Hindu", "job": "Teacher", "education": "BEd",
              "credits": 3, "plan": "FREE", "created_at": "2026-12-20T10:00:00",
              "is_approved": False, "status": "pending"}
    record.update(fields)
    return record


@pytest.fixture
def store(monkeypatch):
    """Six records: the three states that look alike, plus the ones that must stay."""
    users = [
        # Left, inside the erasure window: the record is still there and the person is not.
        _member(DEPARTED, DEPARTED_PHONE, status="deleted", account_status="erasure_pending",
                account_closed=True, erasure_state="pending",
                erasure_requested_at="2026-12-21T09:00:00", erasure_due_at="2027-01-04T09:00:00",
                caste=DEPARTED_CASTE),
        # Left, erasure run: the export never carried this row at all, and still must not.
        _member(ERASED, "9000000192", status="deleted", account_status="erasure_pending",
                account_closed=True, erasure_state="erased", full_name=""),
        # Banned in the shape the live store writes: the status string is the ban and
        # nothing sets the legacy is_banned flag, so this row and the pending row below
        # are identical on both flags the payload used to carry.
        _member(BANNED, "9000000193", status="banned", caste=BANNED_CASTE),
        _member(PENDING, "9000000194", status="pending"),
        _member(ACTIVE, "9000000195", status="approved", is_approved=True),
        # Live member, real state. Never excluded, and not "pending" either.
        _member(MARRIED, "9000000196", status="married_fixed", is_approved=True,
                caste=MARRIED_CASTE),
    ]
    before = list(M.DB_USERS)
    reports_before = list(M.DB_REPORTS)
    M.DB_USERS[:] = users
    M.DB_REPORTS[:] = [{"id": "RPT-CLOSED-1", "category": "fake_profile",
                        "category_telugu": "నకిలీ ప్రొఫైల్", "severity": "high",
                        "detail": "synthetic report against a departed member",
                        "at": "2026-12-22T10:00:00", "reporter_id": ACTIVE,
                        "target_id": DEPARTED, "status": "open"}]
    # A trust signal on the departed record: it is evidence a reviewer has to close.
    M.DB_USERS[0]["trust"] = {"band": "review", "score": 60,
                              "reasons": [{"code": "SYNTHETIC_SIGNAL", "detail": "synthetic"}]}
    M._reindex_users()
    yield users
    M.DB_USERS[:] = before
    M.DB_REPORTS[:] = reports_before
    M._reindex_users()


@pytest.fixture
def owner():
    r = CLIENT.post("/api/control/login", json={"username": "owner", "password": OWNER_PASSWORD})
    assert r.status_code == 200, r.text
    yield
    CLIENT.post("/api/control/logout")


def _csv(text: str):
    import csv
    import io

    return list(csv.DictReader(io.StringIO(text.lstrip("\ufeff"))))


def _ids(rows, key="tsap_id"):
    return [str(row.get(key) or "") for row in rows]


# --------------------------------------------------------------- 1. the call sheet
def test_the_lead_list_does_not_carry_a_departed_members_phone(store, owner):
    r = CLIENT.get("/api/control/high-intent-leads", headers=ADMIN)
    assert r.status_code == 200, r.text
    body = r.json()
    leads = _ids(body["leads"])
    print("lead list:", leads)
    assert DEPARTED not in leads, "a departed member is still on the call sheet"
    assert ERASED not in leads, "an erased member is on the call sheet"
    # Two states that are LIVE on a record are still not people to ring: calling someone who
    # has just married is the worst call this product can make, and nobody rings a banned
    # member to sell them a membership. The record views keep both; the call sheet does not.
    assert MARRIED not in leads, "a married_fixed member is on a call sheet"
    assert BANNED not in leads, "a banned member is on a call sheet"
    assert PENDING in leads and ACTIVE in leads, "live members must stay on the sheet"
    assert DEPARTED_PHONE not in r.text, "the departed member's phone number is in the response"


# --------------------------------------------------------------- 2. the export
def test_the_export_keeps_every_row_and_names_the_state(store):
    r = CLIENT.get("/api/admin/export/users.csv", headers=ADMIN)
    assert r.status_code == 200, r.text
    header = r.text.lstrip("\ufeff").splitlines()[0].split(",")
    print("csv header:", header)
    # Both columns, one rule: the raw word for a reader who wants the exact string, and the
    # derived state for the four-state question. Two vocabularies over one predicate.
    assert "member_state" in header, "the export has no member_state column"
    assert "status" in header, "the export has no raw status column"
    rows = {row["profile_id"]: row for row in _csv(r.text)}
    print("csv states:", {k: v.get("member_state") for k, v in rows.items()})
    # Every row is kept. Dropping a row from this file loses history nobody can recover.
    assert DEPARTED in rows, "a departed member's row was dropped from the export"
    assert BANNED in rows and PENDING in rows and ACTIVE in rows and MARRIED in rows
    assert rows[DEPARTED]["member_state"] == "departed"
    assert rows[BANNED]["member_state"] == "banned"
    assert rows[PENDING]["member_state"] == "pending"
    assert rows[ACTIVE]["member_state"] == "active"
    assert rows[MARRIED]["member_state"] == "active", "a married_fixed member is live, not closed"
    # The raw column says the exact word, including the states member_state folds together.
    assert rows[MARRIED]["status"] == "married_fixed"
    assert rows[DEPARTED]["status"] == "deleted"
    assert rows[BANNED]["status"] == "banned"
    # The departed row still shows the record without the person, as it did before.
    assert rows[DEPARTED]["name"] == M.ERASURE.REMOVED_MEMBER


# --------------------------------------------------------------- 3. the admin queue
def test_the_admin_review_queue_hides_a_closed_record_and_keeps_a_banned_one(store):
    r = CLIENT.get("/api/admin/profiles?status=all&limit=100", headers=ADMIN)
    assert r.status_code == 200, r.text
    rows = r.json()["profiles"]
    ids = _ids(rows)
    print("admin all mode:", ids)
    assert DEPARTED not in ids, "a departed member is offered to a moderator as actionable"
    assert ERASED not in ids
    assert BANNED in ids, "a banned member is kept: a ban can be appealed and lifted"
    assert PENDING in ids and MARRIED in ids
    states = {row["tsap_id"]: row.get("member_state") for row in rows}
    print("admin states:", states)
    assert states[BANNED] == "banned"
    assert states[PENDING] == "pending"
    assert states[MARRIED] == "active"


# --------------------------------------------------------------- 4. the console queue
def test_the_console_queue_hides_a_closed_record_and_keeps_a_banned_one(store, owner):
    r = CLIENT.get("/api/control/profile-queue?status=all&page_size=100")
    assert r.status_code == 200, r.text
    body = r.json()
    ids = _ids(body["items"])
    print("console queue all mode:", ids, "matched", body["matched"])
    assert DEPARTED not in ids, "a departed member is work in the console queue"
    assert ERASED not in ids
    assert BANNED in ids
    states = {row["tsap_id"]: row.get("member_state") for row in body["items"]}
    assert states[BANNED] == "banned"
    assert states[MARRIED] == "active"


# --------------------------------------------------------------- 5. the directory
def test_the_directory_shows_every_record_and_says_which_state_it_is_in(store, owner):
    r = CLIENT.get("/api/control/directory?status=all&limit=200")
    assert r.status_code == 200, r.text
    rows = r.json()["profiles"]
    by_id = {row["tsap_id"]: row for row in rows}
    print("directory states:", {k: v.get("member_state") for k, v in by_id.items()})
    # Showing everything is deliberate: an owner looking at a directory wants all of it.
    assert DEPARTED in by_id, "the directory dropped a record it is meant to show"
    assert by_id[DEPARTED]["member_state"] == "departed"
    assert by_id[DEPARTED]["status"] == "deleted", "the raw status stays alongside the state"
    assert by_id[BANNED]["member_state"] == "banned"
    assert by_id[PENDING]["member_state"] == "pending"
    assert by_id[MARRIED]["member_state"] == "active"
    assert all(row.get("member_state") for row in rows), "a directory row carries no state"


# --------------------------------------------------------------- 6. reports and trust
def test_a_report_about_a_departed_member_is_labelled_and_never_dropped(store, owner):
    r = CLIENT.get("/api/control/reports")
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    print("reports:", [(i["report_id"], (i.get("target") or {}).get("member_state")) for i in items])
    mine = next((i for i in items if i["report_id"] == "RPT-CLOSED-1"), None)
    assert mine is not None, "a report about a departed member was dropped from the queue"
    assert (mine.get("target") or {}).get("member_state") == "departed"


def test_a_trust_signal_about_a_departed_member_is_labelled_and_never_dropped(store):
    r = CLIENT.get("/api/trust/queue", headers=ADMIN)
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    mine = [i for i in items if i.get("tsap_id") == DEPARTED]
    print("trust rows for the departed record:", [(i["kind"], i.get("member_state")) for i in mine])
    assert mine, "a trust signal about a departed member was dropped to tidy the list"
    assert mine[0].get("member_state") == "departed"


# --------------------------------------------------------------- 7. the demand matrix
def test_the_demand_matrix_does_not_count_a_departed_member(store, owner):
    r = CLIENT.get("/api/control/demand-matrix")
    assert r.status_code == 200, r.text
    castes = {row["caste"]: row for row in r.json()["matrix"]}
    print("matrix castes:", sorted(castes))
    assert DEPARTED_CASTE not in castes, "a departed member is counted as marketplace demand"
    # Live on the record, and still not looking. The matrix answers "who is looking", so a
    # member whose status says they have just married does not count as demand.
    assert MARRIED_CASTE not in castes, "a married_fixed member is counted as marketplace demand"
    # Neither looking nor available to be looked at: a banned member cannot send an interest
    # request, answer one, or appear to anyone.
    assert BANNED_CASTE not in castes, "a banned member is counted as marketplace demand"
    assert "Reddy" in castes, "live members must still be counted"
    assert castes["Reddy"]["total"] == 2, "the Reddy count is not the members who are looking"


# --------------------------------------------------------------- the payload
def test_the_payload_separates_the_states_that_look_alike(store):
    """The before state: three states, one payload. Then the derived word that splits them."""
    r = CLIENT.get("/api/admin/profiles?status=all&limit=100", headers=ADMIN)
    assert r.status_code == 200, r.text
    rows = {row["tsap_id"]: row for row in r.json()["profiles"]}
    banned, pending = rows[BANNED], rows[PENDING]
    print("banned row state fields:", {k: banned.get(k) for k in ("is_approved", "is_banned", "member_state")})
    print("pending row state fields:", {k: pending.get(k) for k in ("is_approved", "is_banned", "member_state")})
    # Still true, and it is the reason the field exists: on the two flags alone these two
    # records are the same row, and a departed member was the same row as well.
    assert (banned.get("is_approved"), banned.get("is_banned")) == (False, False)
    assert (pending.get("is_approved"), pending.get("is_banned")) == (False, False)
    assert banned.get("member_state") != pending.get("member_state"), \
        "the payload still cannot tell a banned member from a pending one"
    assert "status" not in banned, "the raw status is not what separates them; member_state is"


def test_a_married_member_is_active_and_the_predicate_is_narrower_than_candidate_selection(store):
    married = M.DB_USERS[5]
    assert M.member_state(married) == "active"
    assert M.is_departed_member(married) is False
    # Candidate selection rejects this member. That is why it is not the predicate reused.
    assert M._is_approved_profile(married) is False


def test_a_record_closed_by_its_owner_is_departed_too():
    """`inactive` is an account its owner deactivated, and it is not work either."""
    record = _member("MV-CLOSED-INACTIVE", "9000000197", status="inactive")
    assert M.member_state(record) == "departed"


def test_a_record_whose_status_was_overwritten_after_erasure_is_still_closed():
    """A ban applied after the member left must not bring the record back into a call sheet."""
    record = _member("MV-CLOSED-BANNED-AFTER", "9000000198", status="banned",
                     account_status="erasure_pending", account_closed=True)
    assert M.member_state(record) == "departed"
