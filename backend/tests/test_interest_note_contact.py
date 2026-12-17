"""An interest note must not carry a way to reach the member off-platform.

/requests tells the member "No in-app chat. Contact details follow the profile
owner's acceptance." A 280-character note that accepts a phone number
contradicts that promise on the first message, so the note follows the same
reject rule the profile text fields already use.
"""
import os
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("TSAP_DB_FILE", str(tmp_path / "db.json"))
    monkeypatch.setenv("MANA_VIVAHA_STATE_DIR", str(tmp_path))
    monkeypatch.setenv("APP_ENV", "test")
    import main
    return main, TestClient(main.app)


def _two_members(main):
    main.DB_USERS.clear()
    a = {"tsap_id": "MV7001", "full_name": "Ravi Kumar", "gender": "Groom", "dob": "1992-01-01",
         "status": "approved", "is_approved": True, "is_active": True, "credits": 3,
         "email": "ravi@example.test", "email_verified": True, "phone": "9000000011"}
    b = {"tsap_id": "MV7002", "full_name": "Sita Reddy", "gender": "Bride", "dob": "1994-01-01",
         "status": "approved", "is_approved": True, "is_active": True, "credits": 3,
         "email": "sita@example.test", "email_verified": True, "phone": "9000000012"}
    main.DB_USERS.extend([a, b])
    main.DB_INTERESTS.clear()
    return a, b


def _send(main, client, note):
    a, b = _two_members(main)
    token = main.sign_token(a["tsap_id"])
    return client.post("/api/interest/send",
                       json={"from_id": a["tsap_id"], "to_id": b["tsap_id"], "note": note},
                       headers={"Authorization": "Bearer " + main._browser_auth_token(token)})


@pytest.mark.parametrize("note", [
    "Call me on 9876543210",
    "reach me +91 98765 43210",
    "98765.43210",
    "nine eight seven six five four three two one zero",
    "mail me ravi at the rate gmail dot com",
    "రాజు 9876543210 అని పిలవండి",
])
def test_note_with_contact_details_is_refused(client, note):
    main, c = client
    r = _send(main, c, note)
    assert r.status_code == 400, r.text
    body = r.json()
    assert body.get("reason") == "contact_details_in_note" or "contact" in str(body).lower()


@pytest.mark.parametrize("note", [
    "మీ ప్రొఫైల్ చాలా బాగుంది. మాట్లాడదామా?",
    "Hello, I would like to know more about your family.",
    "We live in the same district and speak the same mother tongue.",
])
def test_ordinary_note_is_still_allowed(client, note):
    main, c = client
    r = _send(main, c, note)
    assert r.status_code == 200, r.text
