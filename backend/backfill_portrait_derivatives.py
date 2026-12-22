"""One-off: write the 4:5 teaser derivative for members who already have a photo.

Run this ONCE, by hand, after the upload-path change lands. It is deliberately not
a migration that runs itself: it reads stored member files and writes new ones, so
it should be run with its report read, not discovered in a boot log.

    python3 backfill_portrait_derivatives.py            # dry run, writes nothing
    python3 backfill_portrait_derivatives.py --apply    # writes the derivative
    python3 backfill_portrait_derivatives.py --apply --rewrite   # redo existing ones

What it reports: how many members were considered, how many derivatives it wrote,
how many it could not (with the reason), and how many had no photo at all. Every
failure is per-member: one unreadable file never stops the run.

Same rules as the upload path: capped at 720x900 so it never upscales, best
effort, and photo_url is never touched. A member whose derivative cannot be made
simply keeps the behaviour they have today.
"""
from __future__ import annotations

import argparse
import os
import sys

import main as M
import portrait_derivative as PD


def _face_box(data: bytes):
    """Best-effort face box, so the crop is centred on the member's head."""
    try:
        verdict = M.check_photo_face(data)
        if verdict.get("ok"):
            return (verdict.get("checks") or {}).get("face_box")
    except Exception:
        pass
    return None


def main_run(apply: bool, rewrite: bool) -> int:
    users = list(M.DB_USERS)
    considered = wrote = skipped_no_photo = already = failed = 0
    failures = []
    for user in users:
        considered += 1
        photo_url = str(user.get("photo_url") or "")
        if not photo_url.startswith("/photos/"):
            skipped_no_photo += 1
            continue
        if user.get("photo_portrait_url") and not rewrite:
            already += 1
            continue
        source_path = os.path.join(M.PHOTO_MEDIA_DIR, os.path.basename(photo_url))
        try:
            with open(source_path, "rb") as handle:
                data = handle.read()
        except OSError as exc:
            failed += 1
            failures.append((user.get("tsap_id", "?"), "unreadable: %s" % exc.__class__.__name__))
            continue
        derived = PD.derive_portrait(data, _face_box(data))
        if not derived:
            failed += 1
            failures.append((user.get("tsap_id", "?"), "derivation returned nothing"))
            continue
        name = os.path.splitext(os.path.basename(photo_url))[0] + "-4x5.jpg"
        target = os.path.join(M.PHOTO_MEDIA_DIR, name)
        if apply:
            try:
                os.makedirs(M.PHOTO_MEDIA_DIR, exist_ok=True)
                M.atomic_write_bytes(target, derived)
            except Exception as exc:
                failed += 1
                failures.append((user.get("tsap_id", "?"), "write failed: %s" % exc.__class__.__name__))
                continue
            previous = str(user.get("photo_portrait_url") or "")
            user["photo_portrait_url"] = f"/photos/{name}"
            if previous and previous != user["photo_portrait_url"]:
                M._drop_portrait_derivative(previous)
        wrote += 1
    if apply and wrote:
        M._persist_core_state()
    print("members considered: %d" % considered)
    print("derivatives %s: %d" % ("written" if apply else "to write (dry run)", wrote))
    print("already had one: %d" % already)
    print("no photo on record: %d" % skipped_no_photo)
    print("could not: %d" % failed)
    for tsap_id, reason in failures:
        print("  %s: %s" % (tsap_id, reason))
    if not apply:
        print("dry run: nothing written. Re-run with --apply.")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="write the derivatives")
    parser.add_argument("--rewrite", action="store_true", help="redo members who already have one")
    args = parser.parse_args()
    sys.exit(main_run(args.apply, args.rewrite))
