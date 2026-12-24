"""The read-only duplicate review script: writes nothing, prints no contact data,
and agrees with the registration rule it is auditing."""
from __future__ import annotations

import hashlib
import json
import os
import random
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
SCRIPT = HERE / "scripts" / "review_duplicate_people.py"


def _store(tmp_path: Path, users: list) -> Path:
    path = tmp_path / "data_db.json"
    path.write_text(json.dumps({"storage_format": "mana-vivaha-core-db-v1", "users": users}), encoding="utf-8")
    return path


def _run(store: Path, *args):
    return subprocess.run([sys.executable, str(SCRIPT), "--db", str(store), *args],
                          capture_output=True, text=True, cwd=str(HERE))


ROWS = [
    {"tsap_id": "MV0001", "full_name": "Sita Lakshmi Devi", "dob": "1998-05-15",
     "caste": "Kamma", "district": "Guntur", "phone": "9848011111", "email": "a@example.com"},
    {"tsap_id": "MV0002", "full_name": "Sita  Lakshmi Devi.", "dob": "1998-05-15",
     "caste": "Kamma", "district": "Guntur", "phone": "9848022222", "email": "b@example.com"},
    {"tsap_id": "MV0003", "full_name": "Ravi Kumar", "dob": "1990-01-02", "father_name": "Ramaiah",
     "caste": "Reddy", "district": "Hyderabad", "phone": "9848033333"},
    {"tsap_id": "MV0004", "full_name": "Ravi Kumar", "dob": "1990-01-02", "father_name": "Krishnaiah",
     "caste": "Kapu", "district": "Hyderabad", "phone": "9848044444"},
    # Telugu script is screened now (letters and marks are kept), so this row is
    # compared against the others and does not collide with them.
    {"tsap_id": "MV0005", "full_name": "సీత లక్ష్మి", "dob": "1998-05-15", "caste": "Kamma",
     "district": "Guntur", "phone": "9848055555"},
    # punctuation and spacing only: normalizes to empty, so the rule cannot compare it
    {"tsap_id": "MV0006", "full_name": "---", "dob": "1998-05-15", "caste": "Kamma",
     "district": "Guntur"},
]


def test_it_finds_the_collision_and_never_prints_contact_fields(tmp_path):
    store = _store(tmp_path, ROWS)
    result = _run(store)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "COLLISIONS: 1 pair" in result.stdout
    assert "MV0001 <-> MV0002" in result.stdout
    assert "matched=name,dob,district,caste" in result.stdout
    assert "MV0003 <-> MV0004" not in result.stdout
    for stream in (result.stdout, result.stderr):
        for secret in ("98480", "@example.com", "phone", "email"):
            assert secret not in stream, (secret, stream[:400])
    assert "Not screenable" in result.stdout and "MV0006" in result.stdout


def test_it_writes_nothing(tmp_path):
    store = _store(tmp_path, ROWS)
    before_hash = hashlib.sha256(store.read_bytes()).hexdigest()
    before_files = sorted(p.name for p in tmp_path.iterdir())
    _run(store)
    _run(store, "--json")
    assert hashlib.sha256(store.read_bytes()).hexdigest() == before_hash
    assert sorted(p.name for p in tmp_path.iterdir()) == before_files


def test_json_mode_is_machine_readable_and_carries_the_file_digest(tmp_path):
    store = _store(tmp_path, ROWS)
    result = _run(store, "--json")
    payload = json.loads(result.stdout)
    assert payload["rows"] == len(ROWS)
    assert payload["sha256"] == hashlib.sha256(store.read_bytes()).hexdigest()
    assert payload["pairs"] == [{"a": "MV0001", "b": "MV0002", "name": "sitalakshmidevi",
                                 "dob": "1998-05-15",
                                 "matched": ["name", "dob", "district", "caste"]}]
    assert payload["unscreenable"] == ["MV0006"]


def test_a_store_with_no_collision_exits_zero(tmp_path):
    store = _store(tmp_path, [ROWS[2], ROWS[3]])
    result = _run(store)
    assert result.returncode == 0, result.stdout
    assert "COLLISIONS: none" in result.stdout


def test_the_script_and_the_registration_rule_agree(tmp_path):
    os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true",
                      MEMBER_COOKIE_SESSIONS="true")
    if "main" not in sys.modules:
        from test_storage import isolate_test_stores

        isolate_test_stores("review-duplicate-people")
    sys.path.insert(0, str(HERE))
    import main

    main.check_photo_face = lambda data: {"ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
                                          "checks": {"face_eligibility": "one_face_detected", "face_count": 1}}
    main.check_photo_text = lambda data: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}}
    from fastapi.testclient import TestClient

    import hardening

    hardening.RL_DISABLED = True
    client = TestClient(main.app, raise_server_exceptions=False)

    sys.path.insert(0, str(HERE / "scripts"))
    import calibrate_photo_dup as corpus

    def photo(seed):
        im, _ = corpus.portrait(seed)
        rnd = random.Random(seed)
        px = im.load()
        for y in range(im.size[1]):
            for x in range(im.size[0]):
                r, g, b = px[x, y]
                n = rnd.randint(-45, 45)
                px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)))
        return corpus._encode(im, 90)

    base = {"password": "isolated-test-only", "religion": "Hindu", "caste": "Kamma", "state": "AP",
            "district": "Guntur", "photo_private": "false", "photo_consent_confirmed": "true",
            "height": "5'5\"",
            "marital_status": "Pelli Kaledu",
            "family_type": "Nuclear",
            "job": "Software Engineer",
            "salary": "5-10 Lakh",
            "consent_confirmed": "true", "dob": "1993-07-19", "full_name": "Audit Pair Fixture",
            "height": "5'5\"",
            "marital_status": "Pelli Kaledu",
            "family_type": "Nuclear",
            "job": "Software Engineer",
            "salary": "5-10 Lakh",
            "gender": "Bride",
            "about_myself": "Family oriented, working in Hyderabad, likes music and travelling."}
    for phone, seed in (("9848330001", 701), ("9848330002", 703)):
        r = client.post("/api/register", data=dict(base, phone=phone),
                        files={"photo_file": ("f.jpg", photo(seed), "image/jpeg")})
        assert r.status_code == 200, r.text

    users = [u for u in main.DB_USERS if str(u.get("phone", "")).startswith("984833000")]
    assert len(users) == 2
    recorded = [u for u in users if (u.get("person_staff_hints") or {}).get("possible_duplicate")]
    assert len(recorded) == 1, "the registration path did not flag the pair"
    app_matched = set(recorded[0]["person_staff_hints"]["possible_duplicate"]["matched"])

    store = _store(tmp_path, [{"tsap_id": u.get("tsap_id"), "full_name": u.get("full_name"),
                               "dob": u.get("dob"), "caste": u.get("caste"),
                               "district": u.get("district"),
                               "father_name": u.get("father_name")} for u in users])
    payload = json.loads(_run(store, "--json").stdout)
    assert len(payload["pairs"]) == 1, payload
    assert set(payload["pairs"][0]["matched"]) == app_matched
