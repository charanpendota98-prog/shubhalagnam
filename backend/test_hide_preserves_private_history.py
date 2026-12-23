"""Hide removes the member from read views without destroying either member's history."""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone

os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", WHATSAPP_MODE="off", EMAIL_MODE="off")

from test_storage import isolate_test_stores

isolate_test_stores("hide-preserves-private-history")

from fastapi.testclient import TestClient
import main as M
from hardening import sign_token

HIDDEN, VIEWER = "MV-HIDE-HISTORY-A", "MV-HIDE-HISTORY-B"
NAME, OTHER = "Synthetic Hidden Member", "Synthetic Other Member"
NOTE, NOTE_EN = "Synthetic private request note", "Synthetic translated note"
PHOTO = f"/photos/{HIDDEN}_approved.jpg"
AT = datetime.now(timezone.utc)


def member(tid, name, phone):
    return {"tsap_id": tid, "full_name": name, "phone": phone, "gender": "Groom", "age": 29,
            "status": "approved", "is_active": True, "is_approved": True, "credits": 3,
            "plan": "FREE", "created_at": AT.isoformat(), "district": "Hyderabad",
            "photo_status": "approved", "photo_url": PHOTO if tid == HIDDEN else "",
            "referral_stats": {"leaderboard_opt_in": tid == HIDDEN, "registrations": 1}}


def request(rid, sender, recipient, status):
    return {"request_id": rid, "from_id": sender, "to_id": recipient,
            "from_name": NAME if sender == HIDDEN else OTHER, "to_name": NAME if recipient == HIDDEN else OTHER,
            "status": status, "note": NOTE, "note_en": NOTE_EN, "contact_shared": status == "accepted",
            "observations": [f"Recorded note about {NAME}"], "created_at": AT.isoformat(),
            "expires_at": (AT + timedelta(days=7)).isoformat(),
            "notification_queue": {"owner_queued": True, "preview": f"Stored preview about {NAME}"}}


def auth(tid):
    return {"Authorization": "Bearer " + sign_token(tid)}


def data(client, path):
    response = client.get(path, headers=auth(VIEWER))
    assert response.status_code == 200, (path, response.status_code, response.text)
    return response.json()


def read_surfaces(client, available, stage):
    for part, rid, profile, name_key in (("inbox", "AUDIT-IN", "requester", "from_name"),
                                          ("sent", "AUDIT-OUT", "profile", "to_name")):
        path = f"/api/interest/{part}/{VIEWER}"
        rows = data(client, path)["received" if part == "inbox" else "sent"]
        row = next(row for row in rows if row["request_id"] == rid)
        if available:
            assert row[profile]["full_name"] == NAME and row["note"] == NOTE
        else:
            assert row[profile] == {} and row[name_key] == "Unavailable member", row
            assert row["counterpart_unavailable"] and not row["contact_shared"]
            assert row["note"] == row["note_en"] == ""
            assert not row.get("observations")
            assert all(value not in json.dumps(row) for value in (NAME, NOTE, NOTE_EN, PHOTO))
        print(f"PASS {stage}: {path}")

        status_path = f"/api/interest/status/{rid}"
        status = data(client, status_path)
        assert status["request"]["request_id"] == rid
        if available:
            assert status["request"][name_key] == NAME and status["request"]["note"] == NOTE
        else:
            assert status["request"][name_key] == "Unavailable member"
            assert not status["request"]["contact_shared"]
            assert all(value not in json.dumps(status) for value in (NAME, NOTE, NOTE_EN, PHOTO))
        print(f"PASS {stage}: {status_path}")

    for resource, bucket in (("recently-viewed", "profiles"), ("views", "viewers")):
        path = f"/api/{resource}/{VIEWER}"
        rows = data(client, path)[bucket]
        assert any(row["tsap_id"] == HIDDEN and row["full_name"] == NAME for row in rows) is available
        print(f"PASS {stage}: {path}")

    # The unpaid view must not keep showing a departed viewer's age/community/location.
    path = f"/api/views/{VIEWER}"
    other = M._find_user(VIEWER)
    saved_entitlement = other.pop("whoviewed_until")
    try:
        masked = data(client, path)["viewers_masked"]
        assert len(masked) == int(available), masked
    finally:
        other["whoviewed_until"] = saved_entitlement

    assert any(row["name"] == "S***" for row in data(client, "/api/referral/leaderboard")["leaderboard"]) is available
    assert any(row["story_id"] == "STORY-FIXTURE" for row in data(client, "/api/stories")["stories"]) is available
    expected_name = NAME if available else "Unavailable member"
    referral_path = f"/api/referral/{VIEWER}"
    dashboard = data(client, referral_path)
    assert dashboard["recent_registrations"][0]["name"] == expected_name
    assert dashboard["ledger"][0]["from_name"] == expected_name
    wallet = data(client, referral_path + "/wallet")
    assert wallet["entries"][0]["from_name"] == expected_name and wallet["entries"][0]["amount"] == 50
    assert expected_name in client.get(referral_path + "/wallet.csv", headers=auth(VIEWER)).text
    assert data(client, referral_path + "/earnings")["rows"][0]["name"] == expected_name
    if not available:
        assert NAME not in json.dumps(dashboard) and NOTE not in json.dumps(wallet)
    print(f"PASS {stage}: linked story, leaderboard and referral read views")


def run():
    other = member(VIEWER, OTHER, "9100108702")
    other["whoviewed_until"] = (AT + timedelta(days=7)).isoformat()
    other.update(referral_code="AUDIT0001", referral_stats={"registrations": 1, "wallet": 50,
        "ledger": [{"id": "AUDIT-COMMISSION", "type": "commission", "from": HIDDEN,
                    "from_name": NAME, "note": NOTE, "amount": 50, "first_payment": True,
                    "plan_code": "S_99", "plan_amount": 99, "at": AT.isoformat()}]})
    M.DB_USERS[:] = [{**member(HIDDEN, NAME, "9100108701"), "referred_by": "AUDIT0001"}, other]
    M.A11.STORIES[:] = [{"story_id": "STORY-FIXTURE", "tsap_id": VIEWER, "partner_id": HIDDEN,
                        "status": "approved", "couple_names": NAME, "text": "Synthetic story"}]
    M.DB_INTERESTS[:] = [request("AUDIT-IN", HIDDEN, VIEWER, "accepted"),
                         request("AUDIT-OUT", VIEWER, HIDDEN, "pending")]
    M.DB_VIEWS[:] = [{"tsap_id": a, "viewer_id": b, "at": AT.isoformat()}
                     for a, b in ((HIDDEN, VIEWER), (VIEWER, HIDDEN))]
    M.DB_SAVES[:] = [{"tsap_id": VIEWER, "saved_id": HIDDEN, "at": AT.isoformat(), "note": "Owner reminder"}]
    M.DB_BLOCKS.clear()
    M._reindex_users()
    assert M._persist_core_state()

    client = TestClient(M.app)
    read_surfaces(client, True, "before hide")
    closed = client.post("/api/user/delete-account", headers=auth(HIDDEN),
                         json={"tsap_id": HIDDEN, "intent": "hide", "reason": "privacy_other"})
    assert closed.status_code == 200 and closed.json()["intent"] == "hide", closed.text
    read_surfaces(client, False, "hidden")
    assert data(client, f"/api/saved/{VIEWER}")["saved"] == []
    stored = M.DBSTORE.load()
    assert len(stored["interests"]) == 2 and len(stored["views"]) == 2 and len(stored["saves"]) == 1
    for row in stored["interests"]:
        assert NAME in (row["from_name"], row["to_name"]) and row["note"] == NOTE and row["note_en"] == NOTE_EN
    saved_owner = next(user for user in stored["users"] if user["tsap_id"] == VIEWER)
    assert saved_owner["referral_stats"]["ledger"][0]["from_name"] == NAME
    assert saved_owner["referral_stats"]["ledger"][0]["amount"] == 50
    assert M.A11.STORIES[0]["couple_names"] == NAME
    print("PASS names, notes, views, shortlist, story and referral data are preserved")

    opened = client.post("/api/user/restore-visibility", headers=auth(HIDDEN), json={"tsap_id": HIDDEN})
    assert opened.status_code == 200 and opened.json()["success"], opened.text
    read_surfaces(client, True, "visibility restored")
    assert M.DB_INTERESTS[0]["status"] == "revoked" and not M.DB_INTERESTS[0]["contact_shared"]
    print("PASS restored visibility does not restore revoked contact consent")


if __name__ == "__main__":
    run()
