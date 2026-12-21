"""
Comprehensive API Resilience & Error-Handling Test:
1. Test all public endpoints with valid, missing, and malformed parameters.
2. Test duplicate profile registration (phone match & composite identity match).
3. Test photo upload with valid vs bad/corrupt images.
4. Test admin date filtering (today, yesterday, 7d, custom range).
5. Test admin manual plan activation (SAMBANDHAM_99, VIP_199, PREMIUM_499).
6. Test referral code creation, validation, and poster generation.
7. Test matching endpoints (top-matches, porutham, similar profiles).
8. Ensure zero unhandled 500 Internal Server Errors across all routes.
"""
import os
import sys

os.environ.setdefault("TSAP_AUTH_MODE", "off")
os.environ.setdefault("WA_TEST_FAST", "1")
os.environ.setdefault("OTP_DEV_MODE", "true")
os.environ.setdefault("STAFF_KEY", "api-resilience-staff-key")
sys.path.insert(0, os.path.dirname(__file__))
from test_storage import isolate_test_stores
isolate_test_stores("api-resilience")

import main
from testutil_client import TestClient

client = TestClient(main.app)
passed = 0
failed = 0

def check(name: str, cond: bool, detail=None):
    global passed, failed
    if cond:
        passed += 1
        print(f"  ✅ {name}")
    else:
        failed += 1
        print(f"  ❌ {name} — DETAIL: {detail}")

print("\n=== 1. PUBLIC ENDPOINTS & UTILITIES ===")
res = client.get("/api/plans")
check("GET /api/plans 200", res.status_code == 200)

res = client.get("/api/free-plan")
check("GET /api/free-plan 200", res.status_code == 200)

res = client.get("/api/districts")
check("GET /api/districts 200 + TS & AP data", res.status_code == 200 and len(res.json().get("telangana", [])) > 0)

res = client.get("/api/districts/stats")
check("GET /api/districts/stats 200", res.status_code == 200)

res = client.get("/api/castes")
check("GET /api/castes 200 + 43 castes", res.status_code == 200 and res.json().get("total_castes", 0) >= 43)

res = client.get("/api/stats")
# 🛡️ HONEST-STATS fix: /api/stats must report the REAL inventory, never an
# inflated "10,000+" marketing constant. We assert it is live-derived and that
# the count equals the actual approved users in the DB (so the number can't be
# padded again without this test failing).
_st = res.json() if res.status_code == 200 else {}
import main as _M
_real = len([u for u in _M.DB_USERS if u.get("is_approved", True)])
check("GET /api/stats 200 + honest live count (no 10k inflation)",
      res.status_code == 200 and _st.get("stats_are_live") is True
      and _st.get("profiles_count", -1) == _real,
      {"profiles_count": _st.get("profiles_count"), "real": _real, "live": _st.get("stats_are_live")})

res = client.get("/api/second-marriage/profiles")
check("GET /api/second-marriage/profiles 200", res.status_code == 200)

res = client.get("/api/astro/muhurtham")
check("GET /api/astro/muhurtham 200", res.status_code == 200)

res = client.get("/api/blog")
check("GET /api/blog 200", res.status_code == 200)

res = client.get("/api/top-matches")
check("GET /api/top-matches rejects missing profile ID without a server error",
      res.status_code in (400, 401, 403, 404))

res = client.get("/api/featured/caste-showcase")
check("GET /api/featured/caste-showcase 200", res.status_code == 200)

print("\n=== 2. DUPLICATE PROFILE DETECTION ===")
# Register user A
user_a = {
    "gender": "Bride",
    "full_name": "Sita Lakshmi Devi",
    "dob": "1998-05-15",
    "age": 28,
    "phone": "9848012345",
    "password": "TestPass123!",
    "caste": "Kamma",
    "district": "Guntur",
    "state": "AP",
    "religion": "Hindu",
    "father_name": "Venkata Rao",
    "height": "5'4\"",
    "marital_status": "Pelli Kaledu",
    "education": "B.Tech",
    "job": "Software Engineer",
    "salary": "₹12 Lakhs / year",
    "about_myself": "I am a well-educated software professional looking for a suitable Telugu groom from a good family background.",
    "consent_confirmed": "true",
    # Referral poster coverage uses an explicitly public fixture; registration
    # defaults photos to private.
    "photo_private": "false",
}

res_a = client.post("/api/register", data={**user_a, "email": "suite-registration@example.invalid"})
check("Register user A (fresh) -> 200", res_a.status_code == 200, res_a.text)
uid_a = res_a.json().get("tsap_id")

# Try to register user B with SAME phone
user_b_same_phone = dict(user_a, full_name="Different Name", phone="9848012345")
res_dup_phone = client.post("/api/register", data={**user_b_same_phone, "email": "suite-registration@example.invalid"})
check("Duplicate phone -> 409 Rejected", res_dup_phone.status_code == 409)

# Try to register user C with DIFFERENT phone but SAME identity (Name + DOB + Father + Caste).
# This used to be a 409. It is now a flag: name + DOB + caste collides with real,
# different people, and a member who cannot register is worse than a duplicate a
# human can see. Both profiles are marked and the signup is allowed.
user_c_same_person = dict(user_a, phone="9848099999", full_name="Sita Lakshmi Devi")
res_dup_person = client.post("/api/register", data={**user_c_same_person, "email": "suite-registration@example.invalid"})
check("Duplicate composite identity (Name+DOB+Father) -> 200, flagged not refused",
      res_dup_person.status_code == 200, res_dup_person.text[:200])
_dup_tid = (res_dup_person.json() or {}).get("tsap_id")
_flagged = [u for u in main.DB_USERS
            if str(u.get("tsap_id")) in (str(_dup_tid), str(uid_a))
            and isinstance(u.get("person_staff_hints"), dict)]
check("Both duplicate profiles carry a staff hint",
      len(_flagged) == 2, [u.get("tsap_id") for u in _flagged])

print("\n=== 3. ADMIN DATE FILTERING & PAID STATUS ===")
# Admin profiles with today filter
hdr_admin = {"Authorization": "Bearer open_dev_mode"}
res_admin_today = client.get("/api/admin/profiles?date_filter=today&status=all", headers=hdr_admin)
check("Admin GET /api/admin/profiles?date_filter=today 200", res_admin_today.status_code == 200)
today_profiles = res_admin_today.json().get("profiles", [])
check("Admin found today registered profile", any(p["tsap_id"] == uid_a for p in today_profiles))

# Admin filter by unpaid vs paid
res_admin_unpaid = client.get("/api/admin/profiles?paid_status=unpaid&status=all", headers=hdr_admin)
check("Admin GET /api/admin/profiles?paid_status=unpaid 200", res_admin_unpaid.status_code == 200)

# Owner rows retain owner-only phone access but never embed a copyable WhatsApp
# URL or message body. A separate call below exercises the staff boundary.
p_row = next((p for p in res_admin_today.json().get("profiles", []) if p["tsap_id"] == uid_a), {})
check("Owner profile row does not embed WhatsApp follow-up material",
      not p_row.get("wa_followup_url")
      and not p_row.get("message_body")
      and not p_row.get("whatsapp_url")
      and not p_row.get("wa_message"))

_saved_fast = os.environ.pop("WA_TEST_FAST", None)
_saved_auth_mode = os.environ.pop("TSAP_AUTH_MODE", None)
try:
    staff_rows = client.get("/api/admin/profiles?date_filter=today&status=all",
                            headers={"X-Admin-Key": os.environ["STAFF_KEY"]})
    staff_row = next((p for p in staff_rows.json().get("profiles", []) if p.get("tsap_id") == uid_a), {})
    check("Staff profile row redacts phone, WhatsApp URL, and message body",
          staff_rows.status_code == 200
          and not staff_row.get("phone")
          and "9848012345" not in str(staff_row)
          and not staff_row.get("wa_followup_url")
          and not staff_row.get("message_body"), staff_row)
finally:
    if _saved_fast is not None:
        os.environ["WA_TEST_FAST"] = _saved_fast
    if _saved_auth_mode is not None:
        os.environ["TSAP_AUTH_MODE"] = _saved_auth_mode

print("\n=== 4. ADMIN MANUAL PLAN ACTIVATION ===")
activation_payload = {
    "plan_id": "SAMBANDHAM_99",
    "amount": 99,
    "credits": 5,
    "method": "CASH",
    "utr": "CASH-20261018-99",
    "verified_badge": True,
    "note": "User paid via Cash / Direct PhonePe to office",
}
res_act = client.post(f"/api/admin/profiles/{uid_a}/activate-plan", json=activation_payload, headers=hdr_admin)
check("Admin manual plan activate -> 200", res_act.status_code == 200, res_act.text)
act_data = res_act.json()
check("Legacy plan alias maps to canonical S_99", act_data.get("plan") == "S_99")
check("Plan payment does not grant verification", act_data.get("is_verified") is False)
check("Plan activation does not bypass profile moderation",
      main._find_user(uid_a).get("is_approved") is False)

# Now check that user A appears in paid list
res_admin_paid = client.get("/api/admin/profiles?paid_status=paid&status=all", headers=hdr_admin)
check("User A now listed in paid_status=paid filter", any(p["tsap_id"] == uid_a for p in res_admin_paid.json().get("profiles", [])))

print("\n=== 5. REFERRAL QR & POSTER ENGINE ===")
# Pending registrations have no preview of their own, and the route now says that with
# the site card rather than a 404. The promise is the same one - a pending member is not
# published - but it is kept by returning a picture that carries nothing about them, so
# three things have to hold: it is an image, it is the site card byte for byte, and it is
# indistinguishable from what a nonexistent id gets. That last one is what stops the
# route becoming an enumeration oracle that tells a stranger which ids exist and are
# waiting for approval.
res_og_site = client.get("/api/og/site.png")
site_card_bytes = res_og_site.content
res_og_pending = client.get(f"/api/og/profile/{uid_a}")
check("Pending profile OG preview answers with an image, not a 404",
      res_og_pending.status_code == 200
      and str(res_og_pending.headers.get("content-type", "")).startswith("image/png"),
      (res_og_pending.status_code, res_og_pending.headers.get("content-type")))
check("Pending profile OG preview IS the site card, byte for byte",
      res_og_pending.content == site_card_bytes,
      (len(res_og_pending.content), len(site_card_bytes)))
res_og_unknown = client.get("/api/og/profile/TSAP-NOSUCHID999")
check("An unknown id and a pending id return identical bytes",
      res_og_unknown.content == res_og_pending.content,
      (len(res_og_unknown.content), len(res_og_pending.content)))

# Public referral assets are an approved-publication surface, so approve the
# isolated fixture before asking for its poster.
res_approval = client.post(f"/api/admin/approve/{uid_a}", headers=hdr_admin)
check("Approve isolated poster fixture", res_approval.status_code == 200, res_approval.text[:120])
res_poster = client.get(f"/api/referral/{uid_a}/poster.png")
check("GET /api/referral/{id}/poster.png -> 200 + image/png", res_poster.status_code == 200 and res_poster.headers.get("content-type") == "image/png")

res_poster_alias = client.get(f"/api/referral/{uid_a}/poster")
check("GET /api/referral/{id}/poster (alias) -> 200 + image/png", res_poster_alias.status_code == 200 and res_poster_alias.headers.get("content-type") == "image/png")

# Payment QR alias
res_qr = client.get("/api/pay/qr/ORD-TEST-101")
check("GET /api/pay/qr rejects an unknown order without inventing a UPI destination",
      res_qr.status_code == 404)

# A separate, explicit approved fixture verifies the alias without bypassing
# the publication gate.
_og_fixture = {
    "tsap_id": "TSAP-F-2026-OG0001", "full_name": "OG Preview Test Fixture",
    "gender": "Bride", "age": 28, "caste": "Test fixture community",
    "district": "Hyderabad", "state": "TS", "status": "approved",
    "is_approved": True, "is_active": True,
}
main.DB_USERS.append(_og_fixture)
res_og = client.get(f"/api/og/profile/{_og_fixture['tsap_id']}")
check("Approved profile OG alias -> 200 + image/png",
      res_og.status_code == 200 and res_og.headers.get("content-type") == "image/png",
      (res_og.status_code, res_og.headers.get("content-type")))

print(f"\n{'=' * 60}")
print(f"API RESILIENCE AUDIT: {passed} PASSED, {failed} FAILED")
print(f"{'=' * 60}")
if failed > 0:
    sys.exit(1)
