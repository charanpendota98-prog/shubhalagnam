"""One predicate for "approved": the console and the public site must agree.

The console used to answer "approved" twice over. The admin directory accepted any
truthy ``is_approved`` whatever the record's status said:

    str(u.get("status", "pending")) == status or (status == "approved" and u.get("is_approved"))

while the queue and the admin list read the status alone, through ``_queue_status``.
Every member-facing listing asks ``_is_approved_profile``, which checks status first and
fails closed on pending, rejected, deleted, married_fixed, banned, inactive and hidden.
So the two surfaces could disagree in both directions:

  * a member approved and then set back to pending (or deleted) counted as approved in
    the directory and was invisible on the site - the console overstates the pool;
  * a member whose status says approved but whose flag was cleared counted in the queue
    and was invisible on the site.

The live store does not contain either shape today, which is why nothing is visibly
wrong yet. This proof builds them. It reads the console's own endpoints and the public
predicate over the same fixtures, and it also checks the shape that must not be lost:
a record that claims approval without meeting the predicate stays visible to staff under
pending, because a human has to look at it.

Run with ``python test_console_approved_one_predicate.py`` (no pytest needed).
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ENV", "test")
os.environ["TSAP_AUTH_MODE"] = "enforce"
os.environ.setdefault("TSAP_AUTH_SECRET", "console-approved-test-secret")
os.environ.setdefault("PHOTO_CHECK_LOCK", "/tmp/manavivaha-console-approved-test.lock")
import control_auth  # noqa: E402

OWNER_USERNAME = "owner"
OWNER_PASSWORD = "Owner@Approved2026!"
os.environ["CONTROL_OWNER_USERNAME"] = OWNER_USERNAME
os.environ["CONTROL_OWNER_PASSWORD_HASH"] = control_auth.password_hash(OWNER_PASSWORD)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("console-approved-one-predicate")

import hardening  # noqa: E402
import main  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)

ADMIN_HEADERS = {"X-Admin-Key": hardening.ADMIN_KEY}
PASSED: list[str] = []
FAILED: list[str] = []


def check(name: str, condition: bool, detail: object = "") -> None:
    if condition:
        PASSED.append(name)
        print(f"  PASS  {name}")
    else:
        FAILED.append(name)
        print(f"  FAIL  {name}  |  {detail}")


def fixture(tsap_id: str, status: str, **overrides) -> dict:
    row = {
        "tsap_id": tsap_id,
        "full_name": f"Fixture {tsap_id}",
        "phone": f"90000{tsap_id[-4:]}",
        "gender": "Bride",
        "caste": "Reddy",
        "district": "Hyderabad",
        "state": "TS",
        "created_at": "2026-12-20T10:00:00",
        "status": status,
    }
    row.update(overrides)
    return row


# Six shapes. The first three are the ones the console used to over-count; the next two
# are the reverse direction; the last is the store's normal no-status shape.
FIXTURES = [
    fixture("MVFIX0001", "approved", is_approved=True),          # genuinely approved
    fixture("MVFIX0002", "pending", is_approved=True),           # flag without status
    fixture("MVFIX0003", "deleted", is_approved=True),           # flag on a closed record
    fixture("MVFIX0004", "approved"),                            # status without flag
    fixture("MVFIX0005", "approved", is_approved=False),         # flag cleared, status left
]
# A record with no status key at all: the shape the backfill describes for this store.
_no_status = fixture("MVFIX0006", "approved", is_approved=True)
_no_status.pop("status")
FIXTURES.append(_no_status)
main.DB_USERS.extend(FIXTURES)


def legacy_console_approved(user: dict, status: str = "approved") -> bool:
    """The pre-patch control-directory expression, verbatim."""
    return bool(str(user.get("status", "pending")) == status
                or (status == "approved" and user.get("is_approved")))


def site_approved_ids() -> set:
    return {u["tsap_id"] for u in FIXTURES if main._is_approved_profile(u)}


def directory_ids(status: str) -> set:
    body = client.get(f"/api/control/directory?status={status}").json()
    assert body.get("success") is True, body
    return {row["tsap_id"] for row in body["profiles"]}


def owner_login() -> None:
    r = client.post("/api/control/login", json={"username": OWNER_USERNAME, "password": OWNER_PASSWORD})
    assert r.status_code == 200, r.text


print("\n=== 1. THE FIXTURES DISAGREE TODAY ===")
before_ids = {u["tsap_id"] for u in FIXTURES if legacy_console_approved(u)}
site_ids = site_approved_ids()
print(f"  legacy console approved : {sorted(before_ids)}  ({len(before_ids)})")
print(f"  public site approved    : {sorted(site_ids)}  ({len(site_ids)})")
check("the two answers differ on these fixtures", before_ids != site_ids,
      {"console": sorted(before_ids), "site": sorted(site_ids)})
check("flag + pending is counted by the legacy console", "MVFIX0002" in before_ids)
check("flag + pending is invisible on the site", "MVFIX0002" not in site_ids)
check("flag + deleted is counted by the legacy console", "MVFIX0003" in before_ids)
check("flag + deleted is invisible on the site", "MVFIX0003" not in site_ids)
check("flag with no status key is counted by both", "MVFIX0006" in before_ids and "MVFIX0006" in site_ids)

print("\n=== 2. THE CONSOLE DIRECTORY NOW ANSWERS WITH THE SITE PREDICATE ===")
owner_login()
after_ids = directory_ids("approved")
print(f"  console directory approved after patch : {sorted(after_ids)}  ({len(after_ids)})")
check("directory approved set equals the site set", after_ids == site_ids,
      {"directory": sorted(after_ids), "site": sorted(site_ids)})
check("flag + pending no longer counted in the console", "MVFIX0002" not in after_ids)
check("flag + deleted no longer counted in the console", "MVFIX0003" not in after_ids)
check("the genuinely approved record is still counted by both",
      "MVFIX0001" in after_ids and "MVFIX0001" in site_ids)

print("\n=== 3. THE REVERSE DIRECTION: STATUS APPROVED WITHOUT THE FLAG ===")
check("status approved with no flag is counted by the site", "MVFIX0004" in site_ids)
check("status approved with no flag is still counted by the console", "MVFIX0004" in after_ids,
      "the predicate falls back to the status when the flag is absent")
check("status approved with the flag cleared is not counted by the site", "MVFIX0005" not in site_ids)
check("status approved with the flag cleared was counted by the legacy console", "MVFIX0005" in before_ids)
check("status approved with the flag cleared is not counted by the console now", "MVFIX0005" not in after_ids)

print("\n=== 4. NOTHING FALLS OFF THE CONSOLE ===")
check("status=all still lists every record", directory_ids("all") == {u["tsap_id"] for u in FIXTURES})
check("flag + pending is still visible to staff, under pending", "MVFIX0002" in directory_ids("pending"),
      sorted(directory_ids("pending")))
check("flag + deleted is still visible to staff, under deleted", "MVFIX0003" in directory_ids("deleted"),
      sorted(directory_ids("deleted")))
check("status approved with the flag cleared is still visible, under pending",
      "MVFIX0005" in directory_ids("pending"), sorted(directory_ids("pending")))
check("the queue shows flag + pending under pending too",
      "MVFIX0002" in {row["tsap_id"] for row in client.get("/api/control/profile-queue?status=pending").json()["items"]})

print("\n=== 5. THE OTHER CONSOLE SURFACES AGREE TOO ===")
queue_ids = {row["tsap_id"] for row in client.get("/api/control/profile-queue?status=approved").json().get("items", [])}
check("control profile queue approved set equals the site set", queue_ids == site_ids,
      {"queue": sorted(queue_ids), "site": sorted(site_ids)})

admin = client.get("/api/admin/profiles?status=approved&limit=100", headers=ADMIN_HEADERS).json()
admin_ids = {row["tsap_id"] for row in admin.get("items", admin.get("profiles", []))}
check("admin profiles approved set equals the site set", admin_ids == site_ids,
      {"admin": sorted(admin_ids), "site": sorted(site_ids)})

analytics = client.get("/api/control/analytics").json()
check("analytics approved total equals the site count",
      analytics["totals"]["approved"] == len(site_ids),
      {"analytics": analytics["totals"]["approved"], "site": len(site_ids)})
check("analytics pending total counts the records the console keeps visible",
      analytics["totals"]["pending"] == sum(1 for u in FIXTURES if main._console_bucket(u) == "pending"),
      {"analytics": analytics["totals"]["pending"]})
funnel = {row["step"]: row["count"] for row in analytics["funnel"]}
check("analytics funnel approved step equals the site count",
      funnel["approved"] == len(site_ids), funnel)

print("\n=== 6. review_state CANNOT PUT A RECORD IN A REVIEWER'S BUCKET ===")
# The resubmission has to change status, not only review_state: this is the behaviour
# scripts/resubmit-enters-review.test.mjs exists for, asserted by calling the function the
# queue filters on rather than by reading the queue's source.
for review_state in ("submitted", "resubmitted", "approved"):
    record = {"tsap_id": "MVFIX0101", "status": "rejected", "review_state": review_state,
              "is_approved": False}
    bucket = main._console_bucket(record)
    check(f"a rejected record whose review_state says {review_state} stays in the rejected bucket",
          bucket == "rejected", bucket)
check("the pending queue is exactly the records whose bucket is pending",
      {row["tsap_id"] for row in client.get("/api/control/profile-queue?status=pending").json()["items"]}
      == {u["tsap_id"] for u in FIXTURES if main._console_bucket(u) == "pending"})

print(f"\n# tests {len(PASSED) + len(FAILED)}\n# pass {len(PASSED)}\n# fail {len(FAILED)}")
raise SystemExit(1 if FAILED else 0)
