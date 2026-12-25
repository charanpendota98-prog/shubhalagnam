#!/usr/bin/env python3
"""Re-take the face-size and face-sharpness distribution over a member store.

WHY THIS EXISTS
---------------
face_sharp and the face box are only measured when PHOTO_QUALITY_V2 is shadow or
enforce (main.py _photo_quality_gate). Every photo uploaded while the flag is off
carries no such field and never will, so the store can answer "what would the
gate say about these photos" only by running the gate's own code over the stored
bytes. That is what this tool does, and it is the only way to answer the question
for photos that predate the flag. It is deliberately a tool and not a test: a
test may not carry members' faces.

WHAT IT DOES NOT DO
-------------------
It writes nothing. The store is opened read-only, the media files are opened
read-only, and no file is created outside the temporary directory it prints. It
imports the gate's own photo_quality module from --backend, so the verdicts are
the running code's verdicts rather than a re-implementation, and it sets its own
photo-gate lock directory so a run can never contend with the live app's gate.

WHAT IT REPORTS
---------------
Per photo: the face box in pixels and as a fraction, face_sharp, and the gate's
own verdict under the size rule the code currently ships.
Then, for BOTH size rules, which photos each one refuses, so the two can be
compared on real members instead of on a corpus: the fraction rule that shipped
(FACE_MIN_FRAC 0.12 on width and height) and the pixel rule (face width in pixels
against --face-px, default 100).
And for sharpness: how many sit under FACE_SHARP_MIN as the code ships it, how
many sit under --floor, and how many sit strictly between the two, which is the
only set a floor change would actually move.

USAGE
-----
  sudo /home/ubuntu/venvs/mv-py311-20261221/bin/python \\
      deploy/ci/photo-sharp-distribution.py \\
      --store /home/ubuntu/manavivaha-data/state/data_db.json \\
      --media /home/ubuntu/manavivaha-data/media/photos

  --backend PATH   directory holding photo_quality.py (default: <repo>/backend)
  --floor FLOAT    the candidate sharpness floor to compare against (default 90.0)
  --face-px FLOAT  the candidate face-width floor in pixels (default 100.0)
  --frac FLOAT     the fraction rule to compare against (default 0.12)
  --json           machine-readable output instead of the table
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import statistics
import sys
import tempfile
from pathlib import Path


def _load_store(path: Path):
    """The store's users, from either a list or a keyed dict, in file order."""
    with path.open("rb") as fh:
        raw = fh.read()
    digest = hashlib.sha256(raw).hexdigest()
    data = json.loads(raw)
    users = data.get("users") if isinstance(data, dict) else data
    if isinstance(users, dict):
        users = list(users.values())
    if not isinstance(users, list):
        raise SystemExit("store does not hold a users list or dict")
    return users, digest


def _row(user, media: Path, Q):
    tsap = user.get("tsap_id") or ""
    checks = user.get("photo_checks") if isinstance(user.get("photo_checks"), dict) else {}
    url = user.get("photo_url") or ""
    name = os.path.basename(url)
    row = {
        "tsap_id": tsap,
        "file": name,
        "stored_blur_score": checks.get("blur_score"),
        "stored_face_sharp": checks.get("face_sharp"),
        "bytes": None,
        "image_w": None,
        "image_h": None,
        "face_w_px": None,
        "face_h_px": None,
        "face_w_frac": None,
        "face_h_frac": None,
        "face_sharp": None,
        "verdict": None,
        "error": None,
    }
    if not name:
        row["error"] = "no photo_url"
        return row
    path = media / name
    try:
        data = path.read_bytes()
    except OSError as exc:
        row["error"] = f"unreadable: {exc.strerror or exc}"
        return row
    row["bytes"] = len(data)
    try:
        result = Q.face_quality(data)
    except Exception as exc:  # a gate that raises is a finding, not a crash
        row["error"] = f"{type(exc).__name__}: {exc}"
        return row
    ck = result.get("checks") or {}
    row["verdict"] = result.get("reason")
    row["face_sharp"] = ck.get("face_sharp")
    row["face_count"] = ck.get("face_count")
    row["face_w_frac"] = ck.get("face_w_frac")
    row["face_h_frac"] = ck.get("face_h_frac")
    row["face_w_px"] = ck.get("face_w_px")
    row["face_h_px"] = ck.get("face_h_px")
    if row["face_w_px"] is None and row["face_w_frac"] is not None and checks.get("w"):
        # Older code records only fractions; the pixel width is recoverable from
        # the stored image width, which is the same image the fraction came from.
        row["face_w_px"] = round(row["face_w_frac"] * checks["w"], 1)
    row["image_w"] = checks.get("w")
    row["image_h"] = checks.get("h")
    return row


def _summarise(rows, sharp_min: float, floor: float, face_px: float, frac: float):
    measured = [r for r in rows if r["face_sharp"] is not None]
    sharp = [float(r["face_sharp"]) for r in measured]
    summary = {
        "photos": len(rows),
        "measured": len(measured),
        "skipped_no_single_face": sum(1 for r in rows if r["verdict"] == "SKIPPED"),
        "unavailable": sum(1 for r in rows if r["verdict"] == "FACE_CHECK_UNAVAILABLE"),
        "unreadable": sum(1 for r in rows if r["error"]),
        "sharp_min_shipped": sharp_min,
        "floor_compared": floor,
        "face_px_compared": face_px,
        "frac_compared": frac,
    }
    if sharp:
        summary.update({
            "sharp_min": min(sharp),
            "sharp_median": statistics.median(sharp),
            "sharp_max": max(sharp),
            "refused_at_shipped_floor": sum(1 for x in sharp if x < sharp_min),
            "refused_at_compared_floor": sum(1 for x in sharp if x < floor),
            "between_the_two_floors": sum(1 for x in sharp if floor <= x < sharp_min),
        })
    sized = [r for r in measured if r["face_w_px"] is not None]
    frac_refuses = {r["tsap_id"] for r in sized
                    if (r["face_w_frac"] or 0) < frac or (r["face_h_frac"] or 0) < frac}
    px_refuses = {r["tsap_id"] for r in sized if (r["face_w_px"] or 0) < face_px}
    order = [r["tsap_id"] for r in sized]
    summary["size_refused_by_fraction"] = [t for t in order if t in frac_refuses]
    summary["size_refused_by_pixels"] = [t for t in order if t in px_refuses]
    summary["rescued_by_pixels"] = [t for t in order if t in frac_refuses and t not in px_refuses]
    summary["newly_refused_by_pixels"] = [t for t in order if t in px_refuses and t not in frac_refuses]
    return summary


def _print_table(rows, summary):
    print("%-10s %-34s %-6s %-6s %-8s %-8s %-10s %-22s" % (
        "tsap_id", "file", "w", "h", "face_wpx", "face_frac", "face_sharp", "verdict"))
    for r in rows:
        print("%-10s %-34s %-6s %-6s %-8s %-8s %-10s %-22s" % (
            r["tsap_id"], (r["file"] or "-")[:34],
            r["image_w"] if r["image_w"] is not None else "-",
            r["image_h"] if r["image_h"] is not None else "-",
            r["face_w_px"] if r["face_w_px"] is not None else "-",
            r["face_w_frac"] if r["face_w_frac"] is not None else "-",
            r["face_sharp"] if r["face_sharp"] is not None else "-",
            r["verdict"] or (r["error"] or "-")))
    print()
    print("photos %d | measured %d | skipped (no single face) %d | unavailable %d | unreadable %d" % (
        summary["photos"], summary["measured"], summary["skipped_no_single_face"],
        summary["unavailable"], summary["unreadable"]))
    if "sharp_min" in summary:
        print("face_sharp: min %.1f  median %.1f  max %.1f" % (
            summary["sharp_min"], summary["sharp_median"], summary["sharp_max"]))
        print("under the shipped floor %.1f: %d | under %.1f: %d | strictly between: %d" % (
            summary["sharp_min_shipped"], summary["refused_at_shipped_floor"],
            summary["floor_compared"], summary["refused_at_compared_floor"],
            summary["between_the_two_floors"]))
    print("size rule compared: face width >= %.1f px against fraction %.2f" % (
        summary["face_px_compared"], summary["frac_compared"]))
    print("  refused by fraction: %s" % (summary["size_refused_by_fraction"] or "none"))
    print("  refused by pixels:   %s" % (summary["size_refused_by_pixels"] or "none"))
    print("  rescued by pixels:   %s" % (summary["rescued_by_pixels"] or "none"))
    print("  newly refused:       %s" % (summary["newly_refused_by_pixels"] or "none"))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Face-size and face-sharpness distribution over a member store.")
    ap.add_argument("--store", required=True, help="path to the store JSON (read-only)")
    ap.add_argument("--media", required=True, help="directory holding the member photo files (read-only)")
    ap.add_argument("--backend", default=str(Path(__file__).resolve().parents[2] / "backend"),
                    help="directory holding photo_quality.py")
    ap.add_argument("--floor", type=float, default=90.0, help="candidate sharpness floor to compare (default 90)")
    ap.add_argument("--face-px", type=float, default=100.0, help="candidate face-width floor in pixels (default 100)")
    ap.add_argument("--frac", type=float, default=0.12, help="fraction rule to compare against (default 0.12)")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of the table")
    args = ap.parse_args(argv)

    store_path = Path(args.store)
    media = Path(args.media)
    backend = Path(args.backend)
    if not store_path.is_file():
        raise SystemExit(f"no store at {store_path}")
    if not media.is_dir():
        raise SystemExit(f"no media directory at {media}")
    if not (backend / "photo_quality.py").is_file():
        raise SystemExit(f"no photo_quality.py in {backend}")

    # The gate's own lock directory. Without this the module falls back to a
    # uid-keyed /tmp path, which is the bug the photo-quality lane hit once; and
    # pointing it at the live state dir would contend with the running app.
    if not os.environ.get("MANA_VIVAHA_STATE_DIR", "").strip():
        lock_dir = tempfile.mkdtemp(prefix="photo-sharp-distribution-")
        os.environ["MANA_VIVAHA_STATE_DIR"] = lock_dir
    else:
        lock_dir = os.environ["MANA_VIVAHA_STATE_DIR"]
    sys.path.insert(0, str(backend))
    import photo_quality as Q  # noqa: E402  (import after the lock dir is set)

    users, digest = _load_store(store_path)
    rows = [_row(u, media, Q) for u in users]
    summary = _summarise(rows, float(Q.FACE_SHARP_MIN), args.floor, args.face_px, args.frac)
    summary["store"] = str(store_path)
    summary["store_sha256"] = digest
    summary["media"] = str(media)
    summary["backend"] = str(backend)
    summary["photo_quality_sha256"] = hashlib.sha256((backend / "photo_quality.py").read_bytes()).hexdigest()
    summary["lock_dir"] = lock_dir

    if args.json:
        print(json.dumps({"summary": summary, "rows": rows}, indent=1))
    else:
        _print_table(rows, summary)
        print()
        print("store sha256 %s (read-only, unchanged)" % digest)
        print("photo_quality.py sha256 %s" % summary["photo_quality_sha256"])
        print("lock dir %s" % lock_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
