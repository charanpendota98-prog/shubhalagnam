import json, os, sys
os.environ.setdefault("OTP_DEV_MODE", "true")
os.environ["WA_ENABLED"] = "false"; os.environ["WHATSAPP_MODE"] = "off"; os.environ["OTP_CHANNELS"] = "none"
sys.path.insert(0, ".")
from test_storage import isolate_test_stores
isolate_test_stores("widened-payload")
import main as M
from fastapi.testclient import TestClient
from unittest.mock import patch
c = TestClient(M.app)


def member(tsap, gender, caste, age, created):
    return {"tsap_id": tsap, "full_name": "Test " + tsap, "phone": "90000" + tsap[-4:],
            "gender": gender, "age": age, "dob": "1990-01-01", "caste": caste,
            "sub_caste": "", "religion": "Hindu", "district": "Hyderabad", "state": "TS",
            "marital_status": "Pelli Kaledu", "education": "B.Tech",
            "job": "Software / IT Professional", "salary": "8 LPA", "height": "5.6",
            "mother_tongue": "Telugu", "family_type": "Nuclear", "status": "approved",
            "is_approved": True, "account_status": "active", "photo_url": "", "created_at": created}


M.DB_USERS[:] = [
    dict(member("MVTEST1", "Bride", "Kamma", 42, "2026-12-01T09:00:00+00:00"),
         partner_preferences={"castes": ["Kamma"], "districts": ["Hyderabad"],
                              "marital_statuses": ["Never Married"],
                              "age_min": 40, "age_max": 45, "saved_at": "2026-12-02T09:00:00+00:00"}),
    member("MVTEST2", "Groom", "Kamma", 37, "2026-12-03T09:00:00+00:00"),
    member("MVTEST3", "Groom", "Kamma", 38, "2026-12-04T09:00:00+00:00"),
    member("MVTEST4", "Groom", "Kamma", 29, "2026-12-05T09:00:00+00:00"),
]
with patch.object(M, "token_from_request", lambda request: {"tsap_id": "MVTEST1"}):
    r = c.get("/api/search?age_min=18&age_max=60&sort=new&limit=24&offset=0")
payload = r.json()
json.dump(payload, open("/downloads/search-widened-payload.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(r.status_code, payload.get("total"), payload.get("preferences"))
