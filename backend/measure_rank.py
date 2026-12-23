"""Before/after order for four real-store viewers, on a synthetic pool.

WHAT IS REAL: the 21 member ids, their genders, castes and districts, and each
viewer's saved preference shape (which keys, and the age band), all taken from the
previous lane's read of ranking-store-filtered-5d340c57.json.

WHAT IS INVENTED: each member's own age (the store export did not carry one), their
education, salary, mother tongue and family type, and the seven members who have no
preferences at all. Each viewer's wanted communities and districts are assumed to be
their own community and district, which is the common case but not measured.

So the numbers below show the SHAPE of the change, not the real store's totals.
"""
import json
import os
import sys

os.environ.setdefault("OTP_DEV_MODE", "true")
os.environ["WA_ENABLED"] = "false"
os.environ["WHATSAPP_MODE"] = "off"
os.environ["OTP_CHANNELS"] = "none"
sys.path.insert(0, ".")
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("rank-measure")
import main as M  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from unittest.mock import patch  # noqa: E402

# id, gender, caste, district, own age, wanted band (None = no saved preferences)
ROWS = [
    ("31d83957e4ff", "Groom", "Reddy", "Hyderabad", 25, (22, 27)),
    ("1853f3cbdb09", "Groom", "Viswabrahmin", "Siddipet", 26, (22, 27)),
    ("ffe5bd1f079b", "Bride", "Mudiraj", "Karimnagar", 33, (31, 36)),
    ("2da52cc738d5", "Bride", "Medari", "Bhadradri Kothagudem", 37, (35, 40)),
    ("55a7aed88452", "Groom", "Yadava", "NTR", 26, (23, 28)),
    ("1902dd4bf55d", "Bride", "Yadava", "Chittoor", 30, (28, 33)),
    ("842ffb8ea6b5", "Groom", "Goud", "Guntur", 23, (21, 25)),
    ("6debc90f267a", "Bride", "Vaddera", "Nalgonda", 30, (29, 32)),
    ("85f55ef67d5c", "Groom", "Kamma", "East Godavari", 32, (30, 35)),
    ("ac3f6e1003f7", "Bride", "Kapu", "Kurnool", 31, (28, 36)),
    ("55b8868b02e3", "Bride", "Reddy", "Tirupati", 33, (31, 36)),
    ("dc1c6571b070", "Bride", "Uppara", "Jogulamba Gadwal", 29, (27, 32)),
    ("74a677983564", "Bride", "Arya Vysya", "Annamayya", 32, (30, 35)),
    ("11c7a3e5cf75", "Bride", "Velama", "Tirupati", 41, (39, 44)),
    ("a1b2c3d4e5f6", "Bride", "Reddy", "Hyderabad", 28, None),
    ("b2c3d4e5f6a1", "Bride", "Kamma", "Guntur", 26, None),
    ("c3d4e5f6a1b2", "Groom", "Kapu", "Kurnool", 30, None),
    ("d4e5f6a1b2c3", "Bride", "Velama", "Tirupati", 35, None),
    ("e5f6a1b2c3d4", "Groom", "Mudiraj", "Karimnagar", 29, None),
    ("f6a1b2c3d4e5", "Bride", "Goud", "Guntur", 24, None),
    ("0a1b2c3d4e5f", "Groom", "Arya Vysya", "Annamayya", 34, None),
]

VIEWERS = ["55b8868b02e3", "ac3f6e1003f7", "74a677983564", "842ffb8ea6b5"]


def build():
    M.DB_USERS[:] = []
    for i, (tsap, gender, caste, district, age, band) in enumerate(ROWS):
        row = {"tsap_id": tsap, "full_name": tsap, "phone": "9000000%04d" % i,
               "gender": gender, "age": age, "caste": caste, "district": district,
               "state": "TS", "religion": "Hindu", "marital_status": "Pelli Kaledu",
               "education": "B.Tech", "job": "Software / IT Professional",
               "mother_tongue": "Telugu", "family_type": "Nuclear", "diet": "Vegetarian",
               "salary": "8 LPA", "height": "5.6", "status": "approved",
               "is_approved": True, "account_status": "active",
               "created_at": "2026-12-%02dT09:00:00+00:00" % (i + 1)}
        if band:
            row["partner_preferences"] = {"castes": [caste], "districts": [district],
                                          "states": ["TS"], "marital_statuses": ["Never Married"],
                                          "educations": ["B.Tech"], "jobs": ["Software / IT Professional"],
                                          "age_min": band[0], "age_max": band[1],
                                          "diet": "Vegetarian", "min_salary": "5 LPA",
                                          "height_min": "5.2", "height_max": "6.2"}
        M.DB_USERS.append(row)


c = TestClient(M.app)
out = {}
for viewer in VIEWERS:
    build()
    with patch.object(M, "token_from_request", lambda request, v=viewer: {"tsap_id": v}):
        body = c.get("/api/search?limit=50").json()
    ids = [r.get("tsap_id") for r in (body.get("results") or [])]
    out[viewer] = {"total": body.get("total"), "order": ids[:8],
                   "basis": body.get("ranking_basis"),
                   "prefs": (body.get("preferences") or {}).get("reason") or
                            ("applied" if (body.get("preferences") or {}).get("applied") else None)}
print(json.dumps(out, indent=1))
