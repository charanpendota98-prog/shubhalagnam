"""A story takes a decision only when the story is pending and its member is open.

Four instances of one defect class were found on the member review path tonight; this is
the fifth, on stories. review_story wrote approved or rejected onto any story it was
given, so an approved story could be approved again, a rejected one flipped, and a story
belonging to a deleted member approved and published with a share_text.

Ids only. Every member and story here is seeded, not read from the store.
"""
import os, socket
os.environ.update(APP_ENV='test', ENV='test', TSAP_AUTH_MODE='enforce',
                  TSAP_AUTH_SECRET='story-decision-isolated-secret', WA_MODE='off',
                  STAFF_KEY='story-decision-staff-key')
from test_storage import isolate_test_stores
isolate_test_stores('story-decision')
real_connect = socket.socket.connect
socket.socket.connect = lambda self, address: None
import main, advanced11 as A11
from main import app



def member(tsap_id, status="approved", approved=True, banned=False):
    u = {"tsap_id": tsap_id, "full_name": "Fictional Member", "gender": "Bride",
         "phone": "9000000001", "password_hash": "x", "is_approved": approved,
         "status": status, "is_banned": banned, "photo_status": "approved",
         "created_at": "2026-12-01T00:00:00"}
    main.DB_USERS.append(u)
    return u


def story(sid, tsap_id, status="pending"):
    rec = {"story_id": sid, "tsap_id": tsap_id, "couple_names": "Fictional Couple",
           "text": "A fictional story written for this test.", "status": status,
           "likes": 0, "created_at": "2026-12-01T00:00:00", "reviewed_at": "", "review_note": ""}
    A11.STORIES.append(rec)
    return rec


# The route is owner-only and this test is about the route's own guard, not the auth
# layer, so require_admin is stubbed to an owner identity. Everything below is the real
# route function.
main.require_admin = lambda request, staff_ok=False: {"role": "owner"}


class _Act:
    def __init__(self, status_code, text=""):
        self.status_code = status_code
        self.text = text


def act(sid):
    try:
        main.admin_story_action(sid, {"action": "approve", "note": "ok"}, None)
        return _Act(200)
    except Exception as exc:  # HTTPException
        return _Act(getattr(exc, "status_code", 500), str(getattr(exc, "detail", exc)))


member("T-OPEN")
member("T-DELETED", status="deleted", approved=False)
member("T-MARRIED", status="married_fixed")
story("S-OPEN", "T-OPEN")
story("S-DELETED", "T-DELETED")
story("S-MARRIED", "T-MARRIED")
story("S-ALREADY", "T-OPEN", status="approved")
story("S-ORPHAN", "T-NOBODY")

r = act("S-OPEN")
assert r.status_code == 200, f"a pending story from an open member was refused: {r.status_code} {r.text[:200]}"
assert act("S-DELETED").status_code == 409, "a deleted member's story took a decision"
assert act("S-MARRIED").status_code == 409, "a married_fixed member's story entered the queue as available"
assert act("S-ALREADY").status_code == 409, "a story that already had a decision took another one"
assert act("S-ORPHAN").status_code == 409, "a story with no member took a decision"
assert act("S-MISSING").status_code == 404, "an unknown story did not answer 404"

# And the predicate itself, as a table, so a new story status has to be decided here.
for status, expected in {"pending": True, "approved": False, "rejected": False,
                         "removed": False, "": False}.items():
    got = main.story_is_actionable({"status": status, "tsap_id": "T-OPEN"})
    assert got is expected, f"story_is_actionable(status={status!r}) should be {expected}"

print("story decisions require a pending story and an open member: OK")
