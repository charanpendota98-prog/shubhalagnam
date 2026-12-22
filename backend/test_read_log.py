"""The record of who saw what is written by the server on the read path.

Before this, the only view record was POST /api/view, which the client chooses to send:
a viewer who fetched a profile and never posted left no trace at all, and photo, card and
birth-field reads logged nothing. The profile read is the moment star, rasi, gothram and
the photo URL leave the server, so that is where the row is written now.

What this proves, by reading the row back after a real request rather than by asserting
that a function was called:

  * a member's profile read writes one row per disclosed field, visible to the owner;
  * an anonymous read writes nothing, because it disclosed nothing;
  * the owner reading their own record writes nothing;
  * a refused read (a pending member, a blocked pair) writes nothing;
  * two reads write two rows, because the log is a record and not a debounce;
  * the owner can ask the two questions the log exists to answer, filtered by field;
  * a failed log write does not fail the member's request, and the failure is counted.

Synthetic members only, isolated temp store, no real member record.
"""
from pathlib import Path
import sys, os, secrets

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_storage import isolate_test_stores

isolate_test_stores("read-log")
os.environ.update(TSAP_AUTH_MODE="prod", TSAP_AUTH_SECRET=secrets.token_hex(32), APP_ENV="production",
                  ADMIN_KEY=secrets.token_hex(32), STAFF_KEY=secrets.token_hex(32),
                  TSAP_API_KEY=secrets.token_hex(32))
import main as M
import profile_grants as G
from fastapi.testclient import TestClient
from PIL import Image

# THE FLUSH CONTRACT THESE WINDOWS REST ON, and it is a side effect rather than a design.
# GET /api/profile/{id}/grants/log flushes the buffered rows before it answers. Four of the
# five measured windows below (2, 3a, 3d, 6) open with that GET and close with another, and
# they are correct today only because of it: a read that writes rows leaves them buffered
# until something flushes, so a window that did not open with a flush would count the
# previous read's rows as its own.
#
# Measured rather than assumed: a read, then a GET with no explicit flush, then an explicit
# flush, took the row count 0, then 2, then 2. The GET is what flushed it.
#
# 3b is the one window that does not rest on the GET, because it had exactly this bug: the
# plain read's rows landed inside the blocked window and would have read as a disclosure
# that never happened. It calls G.flush_views() before its window instead.
#
# If the log endpoint ever stops flushing on read, those four windows break silently. They
# still pass; they just stop measuring what they say they measure.

OWNER, VIEWER, OTHER, PENDING = "SYNRL1", "SYNRL2", "SYNRL3", "SYNRL4"


def member(i, **kw):
    d = {"tsap_id": i, "phone": "9555500000", "full_name": "Synthetic %s" % i, "gender": "Bride",
         "status": "approved", "is_approved": True, "is_active": True, "age": 28,
         "star": "Rohini", "rasi": "Vrishabha", "gothram": "Kashyapa", "dosham": "No",
         "dob": "1996-04-12", "photo_status": "approved", "photo_private": False,
         "privacy_mode": "public", "caste": "Reddy", "education": "B.Tech", "job": "Engineer",
         "district": "Hyderabad"}
    d.update(kw)
    return d


M.DB_USERS[:] = [
    member(OWNER, phone="9555500001", photo_url="/photos/rl-owner.png",
           photo_urls=["/photos/rl-owner.png"]),
    member(VIEWER, phone="9555500002", gender="Groom"),
    member(OTHER, phone="9555500003", gender="Groom"),
    member(PENDING, phone="9555500004", status="pending", is_approved=False),
]
assert M._persist_core_state()
photo = Path(M.PHOTO_MEDIA_DIR) / "rl-owner.png"
photo.parent.mkdir(parents=True, exist_ok=True)
Image.new("RGB", (24, 24), (12, 84, 196)).save(photo)

client = TestClient(M.app, raise_server_exceptions=False)
owner_h = {"X-TSAP-Token": M.sign_token(OWNER)}
viewer_h = {"X-TSAP-Token": M.sign_token(VIEWER)}
rows = []


def check(name, ok, detail=""):
    rows.append({"case": name, "pass": bool(ok), "detail": detail})


def log_rows(headers=None, field=""):
    path = "/api/profile/%s/grants/log" % OWNER
    if field:
        path += "?field=" + field
    response = client.get(path, headers=headers or owner_h)
    body = response.json() if response.status_code == 200 else {}
    return response, (body.get("log") or [])


def view_rows(viewer=None):
    _response, log = log_rows()
    wanted = viewer or VIEWER
    return [r for r in log if r.get("event") == "view_allowed" and r.get("viewer_id") == wanted]


# 1. a real read writes a row per disclosed field, server side
G.flush_views()
before = len(view_rows())
read = client.get("/api/search/%s" % OWNER, headers=viewer_h)
check("1a. the profile read succeeds", read.status_code == 200, read.status_code)
check("1b. it actually disclosed the birth fields",
      (read.json().get("profile") or {}).get("star") == "Rohini",
      (read.json().get("profile") or {}).get("star"))
written = view_rows()
check("1c. the read wrote rows the owner can read back", len(written) == before + 2,
      {"before": before, "after": len(written)})
fields = sorted({r.get("field") for r in written[before:]})
check("1d. one row for the star and rasi, one for the photo",
      fields == ["astro", "photo"], fields)
keys_ok = all(set(r) - {"reason"} == {"id", "at", "event", "owner_id", "viewer_id", "field", "surface"}
              for r in written[before:])
check("1e. the rows name the viewer, the surface and a time, and no value",
      keys_ok and all(r.get("viewer_id") == VIEWER and r.get("surface") == "profile"
                      and r.get("at") for r in written[before:]),
      written[before:][:1])
log_path = Path(G.log_path())
log_text = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
check("1f. the log never contains the value that was read",
      bool(log_text) and "Rohini" not in log_text and "Vrishabha" not in log_text
      and "Kashyapa" not in log_text, "")

# 2. two reads write two rows: a record, not a debounce
before = len(view_rows())
client.get("/api/search/%s" % OWNER, headers=viewer_h)
client.get("/api/search/%s" % OWNER, headers=viewer_h)
after = view_rows()
check("2a. the second and third reads each wrote their own rows", len(after) == before + 4,
      {"before": before, "after": len(after)})
check("2b. the rows carry distinct ids so a sequence is readable",
      len({r.get("id") for r in after}) == len(after), len(after))

# 3. reads that disclosed nothing write nothing
before = len(log_rows()[1])
client.get("/api/search/%s" % OWNER)
client.get("/api/search/%s" % OWNER, headers=owner_h)
after = len(log_rows()[1])
check("3a. anonymous and self reads add no rows", after == before,
      {"before": before, "after": after})
# CHANGED DELIBERATELY (2026-12-19): a blocked viewer used to get 404 here, and a 404 was
# itself the disclosure. The blocked read is now served the payload a stranger gets, so it
# is a disclosure and it is logged like one. test_block_indistinguishable.py asserts the
# blocked and stranger answers are identical bytes; this asserts the log agrees with that.
M.DB_BLOCKS.clear()
# The plain read's rows are buffered, so they land at the next flush - which is the
# blocked read. Without this the window below counts the plain read's two rows and reads
# as if the blocked read had disclosed something.
plain = client.get("/api/search/%s" % OWNER, headers=viewer_h)
G.flush_views()
before_blocked = len(view_rows())
M.DB_BLOCKS.append({"owner": OWNER, "blocked": VIEWER})
blocked = client.get("/api/search/%s" % OWNER, headers=viewer_h)
blocked_rows = len(view_rows()) - before_blocked
M.DB_BLOCKS.clear()
# CHANGED 2026-12-21 by decision: a block now denies the birth fields, and it is decided
# before the grant rather than after it. The old assertion here pinned the opposite - that
# a blocked read was served exactly what the same viewer got without the block - which was
# right while a block was only about contact, and wrong once the rule became "a block is a
# denial everywhere". What still holds is the part that protects the member's privacy: the
# refusal a block produces is the same shape as a no-grant refusal, so a blocked viewer
# cannot tell a block from a missing grant by what comes back.
check("3b. a blocked read is served no birth facts",
      blocked.status_code == plain.status_code
      and "star" not in ((blocked.json() or {}).get("profile") or {}),
      (blocked.status_code, len(blocked.content), len(plain.content)))
check("3b2. and it writes no allowed row, only a denial that names the block",
      blocked_rows == 0 and any(
          r.get("event") == "view_denied" and r.get("viewer_id") == VIEWER
          and r.get("reason") == "blocked" for r in log_rows()[1]),
      (blocked_rows, [r for r in log_rows()[1] if r.get("event") == "view_denied"][-2:]))
refused = client.get("/api/search/%s" % PENDING, headers=viewer_h)
check("3c. a refused read is refused", refused.status_code == 404, refused.status_code)
# A pending member who is SERVED did receive the fields, so that read is logged. Whether an
# unapproved member should be able to browse at all is a product question this patch does
# not answer, and the log records what happened rather than what ought to have happened.
before = len(view_rows(PENDING))
pending_view = client.get("/api/search/%s" % OWNER, headers={"X-TSAP-Token": M.sign_token(PENDING)})
served = pending_view.status_code == 200
logged = len(view_rows(PENDING)) - before
check("3d. a read that disclosed nothing else is logged exactly when it was served",
      (served and logged == 2) or ((not served) and logged == 0),
      {"status": pending_view.status_code, "rows": logged})

# 4. the owner can ask the questions the log exists for. The profile surface discloses
#    the star, the rasi and the gothram, and the log now names that astro rather than
#    birth_details: a member asking "who saw my date of birth" must not be answered with
#    a read that never carried it.
resp, astro_only = log_rows(field="astro")
check("4a. filtering by star and rasi answers who saw them",
      resp.status_code == 200 and bool(astro_only)
      and all(r.get("field") == "astro" for r in astro_only), len(astro_only))
check("4b. that answer names the viewer", any(r.get("viewer_id") == VIEWER for r in astro_only), "")
resp, birth_only = log_rows(field="birth_details")
check("4b2. the birth-details answer is its own bucket and is empty here, because no bundle was read",
      resp.status_code == 200 and not birth_only, len(birth_only))
resp, photo_only = log_rows(field="photo")
check("4c. filtering by photo answers who saw my photo",
      resp.status_code == 200 and bool(photo_only)
      and all(r.get("field") == "photo" for r in photo_only), len(photo_only))
bad, _ = log_rows(field="not_a_field")
check("4d. an unknown field is refused rather than ignored", bad.status_code == 400, bad.status_code)
other_read = client.get("/api/profile/%s/grants/log" % OWNER,
                        headers={"X-TSAP-Token": M.sign_token(OTHER)})
check("4e. another member cannot read this log", other_read.status_code == 403, other_read.status_code)

# 5. a failed log write does not fail the member's request
real_append = G._append_log
failures_before = G.audit_health()["audit_failures"]
G._append_log = lambda row: False
try:
    survivor = client.get("/api/search/%s" % OWNER, headers=viewer_h)
    G.flush_views()
    health = G.audit_health()
finally:
    G._append_log = real_append
check("5a. the read still succeeds when its audit row cannot be written",
      survivor.status_code == 200, survivor.status_code)
check("5b. the failed write is counted rather than swallowed",
      health["audit_failures"] > failures_before,
      {"before": failures_before, "after": health["audit_failures"]})
check("5c. the log keeps working after the failure",
      client.get("/api/search/%s" % OWNER, headers=viewer_h).status_code == 200)

# 6. a field the member restricted is recorded once, by the gate that decided it
# The read path records only openly-served fields, so a restricted field must not produce
# a second row beside the one the gate writes. Asserted rather than reasoned: this counts
# the birth rows across a granted read of a restricted field.
G.set_setting(OWNER, G.FIELD_BIRTH, G.MODE_PER_VIEWER)
G.grant(OWNER, VIEWER, G.FIELD_BIRTH)
G.flush_views()


def birth_rows():
    # The profile surface discloses the star, the rasi and the gothram, and the row names
    # that astro. birth_details is the bundle: the date, the time and the place.
    return [r for r in log_rows()[1] if r.get("field") == "astro"]


before = len(birth_rows())
restricted_read = client.get("/api/search/%s" % OWNER, headers=viewer_h)
after = len(birth_rows())
check("6a. a granted read of a restricted field still serves it",
      restricted_read.status_code == 200
      and (restricted_read.json().get("profile") or {}).get("star") == "Rohini",
      (restricted_read.json().get("profile") or {}).get("star"))
check("6b. and it writes exactly one row, not two", after - before == 1,
      {"before": before, "after": after})
G.revoke(OWNER, VIEWER, G.FIELD_BIRTH)
G.set_setting(OWNER, G.FIELD_BIRTH, G.MODE_PUBLIC)
G.flush_views()

failed = [r for r in rows if not r["pass"]]
print({"count": len(rows), "pass": len(rows) - len(failed), "fail": failed})
assert not failed, failed
