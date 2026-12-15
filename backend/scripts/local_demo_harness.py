"""Local-only harness: two synthetic members, one pending interest, then serve the API.

Nothing here touches a real member record. Both profiles are drawn in-process
from the calibration corpus and the store is a throwaway directory. The face and
photo-text checks are stubbed so it runs without OpenCV.

    python3 backend/scripts/local_demo_harness.py     # API on 127.0.0.1:8000
    BACKEND_URL=http://127.0.0.1:8000 npx next build && npx next start -p 3000

Read docs/LOCAL-DEV-SESSION.md before using it: the cookie session needs
MEMBER_COOKIE_SESSIONS=true, which this script already sets.
"""
import io
import os
import random
import sys

os.environ.update(
    APP_ENV="test", ENV="test", MEMBER_COOKIE_SESSIONS="true", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true",
    TRUST_SIGNALS="shadow", STORE_DIR="/tmp/mv-demo-store",
)
sys.path.insert(0, "/tmp/sg/backend")
sys.path.insert(0, "/tmp/sg/backend/scripts")

import calibrate_photo_dup as corpus  # noqa: E402
import main  # noqa: E402

main.check_photo_face = lambda data: {
    "ok": True, "reason": "FACE_ELIGIBLE", "en": "", "te": "",
    "checks": {"face_eligibility": "one_face_detected", "face_count": 1, "face_box": [120, 90, 180, 220]},
}
main.check_photo_text = lambda data: {"ok": True, "reason": "OK", "en": "", "te": "", "checks": {}}


def photo(seed):
    im, _ = corpus.portrait(seed)
    rnd = random.Random(seed)
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            n = rnd.randint(-45, 45)
            px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)))
    return corpus._encode(im, 90)


BASE = {"password": "demo-only-123", "religion": "Hindu", "caste": "Reddy", "state": "TS",
        "district": "Hyderabad", "photo_private": "false", "photo_consent_confirmed": "true",
        "consent_confirmed": "true", "dob": "1996-05-20"}


def register(client, phone, name, gender, seed):
    data = dict(BASE, phone=phone, full_name=name, gender=gender,
                about_myself="Family oriented, working in Hyderabad. Like music and travel.")
    return client.post("/api/register", data=data,
                       files={"photo_file": ("demo.jpg", photo(seed), "image/jpeg")})


def main_():
    from fastapi.testclient import TestClient

    client = TestClient(main.app)
    a = register(client, "9000000001", "Demo Groom", "Groom", 201)
    b = register(client, "9000000002", "Demo Bride", "Bride", 203)
    print("register", a.status_code, b.status_code)
    for u in main.DB_USERS:
        if str(u.get("phone")) in ("9000000001", "9000000002"):
            u["is_approved"] = True
            u["is_active"] = True
            u["email_verified"] = True
            u["photo_status"] = "approved"
    a_id = next(u["tsap_id"] for u in main.DB_USERS if u.get("phone") == "9000000001")
    b_id = next(u["tsap_id"] for u in main.DB_USERS if u.get("phone") == "9000000002")
    print("ids", a_id, b_id)
    frm = next(u for u in main.DB_USERS if u.get("tsap_id") == a_id)
    to = next(u for u in main.DB_USERS if u.get("tsap_id") == b_id)
    rec = main.create_interest(frm, to, note="మీ ప్రొఫైల్ బాగుంది. మా కుటుంబం మాట్లాడాలనుకుంటోంది.")
    main.DB_INTERESTS.append(rec)
    print("interest record", rec.get("request_id"), rec.get("status"))
    import uvicorn

    uvicorn.run(main.app, host="127.0.0.1", port=8000, log_level="warning")


if __name__ == "__main__":
    main_()
