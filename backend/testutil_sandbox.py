"""Declare a backend test process a photo-check sandbox, before the app is imported.

WHY THIS EXISTS
/api/register runs check_photo_face(): a 5-second subprocess that imports OpenCV and
scores the photo against the committed YuNet model. On a box where that cannot run - no
OpenCV in the interpreter, the model unreadable, or a loaded machine missing the deadline -
the route answers 503 FACE_CHECK_UNAVAILABLE before a member exists. A registration
fixture's assertEqual(200) then dies, and every test in the file fails for a reason the file
is not about, reading like that many product defects. Measured 2026-12-26 by moving the
model file aside: test_admin_approve_refuses_closed_records.py 10 failed of 10 and
test_control_approve_is_idempotent.py 3 failed of 3, every one
"503 != 200 ... FACE_CHECK_UNAVAILABLE", and both green with it back.

WHO SHOULD CALL IT
A file whose subject is not the face gate, and which registers a member with a photo to get
at something else. A file whose subject IS the detector must not: with the pair set
globally, tests/test_photo_face_eligibility.py goes from 12 passed to 12 failed, which is
why this is a per-file call rather than a harness-wide default. The declaration belongs in
the file that means it.

WHAT IT SWITCHES, AND WHY IT CANNOT LEAK
It sets the repo's own two variables, the same ones the gate already reads. Nothing here
changes a product code path. The switch fails closed at two independent places:
sandbox_gates.face_bypass_allowed() refuses it without the sandbox marker and with any
production marker (APP_ENV/NODE_ENV/MANA_VIVAHA_ENV naming production, or a SITE_URL /
CORS_ORIGINS entry pointing at manavivaha.in), and production_gates.sandbox_bypass_refusal()
refuses to boot a production process carrying the pair. When the environment refuses it,
this call says so once on stderr and returns False, so the real detector runs and the box
behaves exactly as it did before this helper existed.
"""
import os
import sys

SANDBOX_KEY = "MANA_VIVAHA_SANDBOX"
REQUEST_KEY = "MANA_VIVAHA_SANDBOX_FACE_BYPASS"


def sandbox_face_bypass() -> bool:
    """Ask for the photo face-check bypass for this process. Returns whether it applies.

    Call once, after ``sys.path`` is set up and before ``import main``.
    """
    os.environ[SANDBOX_KEY] = "1"
    os.environ[REQUEST_KEY] = "1"
    try:
        import sandbox_gates
    except Exception as exc:  # the gate is not importable: say so, run the real check
        print("[testutil_sandbox] could not read the bypass gate (%s); the real detector "
              "will run" % exc, file=sys.stderr, flush=True)
        return False
    allowed, why = sandbox_gates.face_bypass_allowed()
    if not allowed:
        print("[testutil_sandbox] the face-check bypass was refused (%s), so the real "
              "detector runs here: a 503 from it is an environment fault, not this file's "
              "subject" % why, file=sys.stderr, flush=True)
    return allowed
