#!/usr/bin/env python3
"""mv-offbox-carry.py - carry every backup archive this box holds to an off-box destination.

WHY THIS EXISTS
On 2026-12-25 the off-box copy of the backups was made by a task agent on a wake
schedule: mv-backup.timer made the archive and mv-backup-watchdog.timer checked it
had been made and carried, but nothing on the box moved a byte off it - no rclone,
no gsutil, no oci, no cron entry, and the box did not even know the destination
id. The last mile depended on an agent being alive. An alarm that only tells you
it is failing is not a backup. This is that last mile, as a program.

WHAT IT DOES
Finds every data-*.tar.gz.enc under --backups-dir that is not already recorded as
carried, oldest first, and for each one:

  1. requires its .sha256 sidecar and verifies the archive against it;
  2. hands the archive and then the sidecar to --dest-cmd, which uploads them;
  3. requires --verify-cmd to confirm each object landed with the right size;
  4. only after every archive in the pass has passed all three, writes the stamp
     and appends one line per archive to the carry log.

THE ORDER IS THE SAFETY. A stamp written before the sidecar check would claim an
archive is off the box whether or not it arrived. So the stamp is written last,
and a pass that fails anywhere writes neither the stamp nor a log line - the
watchdog's "nothing has left this machine" alarm is then telling the truth.

IT HOLDS NO CREDENTIAL AND KNOWS NO DESTINATION. It calls a destination command
for the upload and a verify command for the confirmation, so the credential lives
in one small wrapper that can only do those two things, rather than in a program
that also walks the filesystem. The contract is in --dest-cmd's help below.

IT REFUSES RATHER THAN GUESSES. No destination command, an unreadable backups
directory, a missing or mismatched sidecar, an upload that exits non-zero, a
verify that does not confirm - each exits non-zero with the failing check named,
and none of them retries into a partial state.

USAGE
  mv-offbox-carry.py --backups-dir /home/ubuntu/backups \\
      --dest-cmd /home/ubuntu/bin/mv-offbox-dest --verify-cmd /home/ubuntu/bin/mv-offbox-verify

  --dest-cmd PATH    uploader: called as `PATH put <local-file> <remote-name>`, must
                     print the remote object id on stdout and exit 0, or exit non-zero.
  --verify-cmd PATH  confirmer: called as `PATH get <remote-name> <expected-bytes>`,
                     must exit 0 only when the object exists with that size.
  --dry-run          print what would be carried and carry nothing.
  --json             machine-readable summary.

EXIT CODES
  0 nothing to carry, or every archive in the pass was carried and recorded
  2 the carrier is misconfigured (no destination command, no backups directory)
  3 an archive's sidecar is missing or does not match - nothing uploaded
  4 an upload or a verification failed - nothing stamped, nothing logged
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ARCHIVE_RE = re.compile(r"^data-\d{8}T\d{6}Z\.tar\.gz\.enc$")
SIDECAR_SUFFIX = ".sha256"


def now_utc() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_carried(log_path: Path, stamp_path: Path) -> set:
    """Names already carried, from the carry log and the stamp. Both are optional.

    The log is the record that matters: it is append-only and names every archive
    carried in every pass. The stamp names only the newest, so it is read as one
    more carried name rather than as the whole set.
    """
    carried = set()
    if log_path.is_file():
        for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if parts:
                carried.add(parts[-1])
    if stamp_path.is_file():
        try:
            data = json.loads(stamp_path.read_text(encoding="utf-8"))
            name = data.get("archive")
            if isinstance(name, str) and name:
                carried.add(name)
        except (OSError, ValueError):
            pass  # an unreadable stamp is not a reason to re-upload everything
    return carried


def find_archives(backups_dir: Path) -> tuple:
    """Return (archives, refusal_reason).

    A GLOB THAT MATCHES NOTHING LOOKS EXACTLY LIKE A BOX WITH NOTHING TO CARRY, and
    on 2026-12-25 that is what this returned against the live box: the archives sit
    in root-owned mode-700 directories, so a caller that could not read them saw
    zero archives and reported "nothing to carry" - a false green on the one thing
    that must never be falsely green. So an empty match is only accepted when the
    directory really is empty: if there are subdirectories and none of them yields
    an archive, this refuses and says so.
    """
    found = []
    try:
        entries = list(backups_dir.iterdir())
    except OSError as exc:
        return [], "cannot read %s: %s" % (backups_dir, exc.strerror or exc)
    subdirs = [e for e in entries if e.is_dir()]
    for sub in subdirs:
        try:
            for path in sorted(sub.glob("data-*.tar.gz.enc")):
                if ARCHIVE_RE.match(path.name):
                    found.append(path)
        except OSError:
            continue
    if not found and subdirs:
        unreadable = 0
        for sub in subdirs:
            try:
                next(sub.iterdir())
            except StopIteration:
                pass
            except OSError:
                unreadable += 1
        return [], ("%d subdirector%s under %s but no data-*.tar.gz.enc matched%s - "
                    "either nothing has been backed up or this program cannot read them"
                    % (len(subdirs), "y" if len(subdirs) == 1 else "ies", backups_dir,
                       " (%d unreadable to this user)" % unreadable if unreadable else ""))
    return found, ""


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_sidecar(archive: Path) -> tuple:
    """Return (ok, detail). Never uploads anything."""
    sidecar = archive.with_name(archive.name + SIDECAR_SUFFIX)
    if not sidecar.is_file():
        return False, "sidecar %s is missing" % sidecar.name
    text = sidecar.read_text(encoding="utf-8", errors="replace").strip()
    parts = text.split()
    if not parts or not re.fullmatch(r"[0-9a-f]{64}", parts[0]):
        return False, "sidecar %s does not start with a sha256" % sidecar.name
    expected = parts[0]
    actual = sha256_of(archive)
    if actual != expected:
        return False, "sidecar mismatch: %s says %s, the archive hashes %s" % (
            sidecar.name, expected[:12], actual[:12])
    return True, expected


def run(cmd: list, timeout: int = 900) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)


def carry_one(archive: Path, dest_cmd: Path, verify_cmd: Path) -> tuple:
    """Upload an archive and its sidecar, then confirm both. Returns (ok, detail, ids)."""
    sidecar = archive.with_name(archive.name + SIDECAR_SUFFIX)
    ids = {}
    for local in (archive, sidecar):
        proc = run([str(dest_cmd), "put", str(local), local.name])
        if proc.returncode != 0:
            return False, "upload of %s exited %d: %s" % (
                local.name, proc.returncode, (proc.stderr or proc.stdout or "").strip()[:200]), ids
        remote_id = (proc.stdout or "").strip().splitlines()
        if not remote_id:
            return False, "upload of %s printed no object id" % local.name, ids
        ids[local.name] = remote_id[0]
    for local in (archive, sidecar):
        proc = run([str(verify_cmd), "get", local.name, str(local.stat().st_size)])
        if proc.returncode != 0:
            return False, "verification of %s failed: %s" % (
                local.name, (proc.stderr or proc.stdout or "").strip()[:200]), ids
    return True, "uploaded and confirmed", ids


def write_stamp(stamp_path: Path, archive_name: str, sha: str, ids: dict, uploaded_utc: str) -> None:
    body = {
        "archive": archive_name,
        "uploaded_utc": uploaded_utc,
        "sha256": sha,
        "drive_file_id": ids.get(archive_name, ""),
        "drive_sidecar_id": ids.get(archive_name + SIDECAR_SUFFIX, ""),
        "sidecar_verified": True,
        "note": "written after the sidecar check and after both objects existed at the destination; a failed carry writes nothing",
    }
    fd, tmp = tempfile.mkstemp(dir=str(stamp_path.parent), prefix=".last-offbox-upload.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(body, fh, indent=1)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, 0o644)
        os.replace(tmp, stamp_path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def append_log(log_path: Path, names: list, utc: str) -> None:
    """Append one line per carried archive, oldest first, after the stamp."""
    with log_path.open("a", encoding="utf-8") as fh:
        for name in names:
            fh.write("%s %s\n" % (utc, name))
        fh.flush()
        os.fsync(fh.fileno())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Carry this box's backup archives off the box.")
    ap.add_argument("--backups-dir", default="/home/ubuntu/backups")
    ap.add_argument("--dest-cmd", default="")
    ap.add_argument("--verify-cmd", default="")
    ap.add_argument("--stamp", default="")
    ap.add_argument("--log", default="")
    ap.add_argument("--order", choices=("newest", "oldest"), default="newest",
                    help="which end of the backlog to carry first (default newest: the data "
                         "whose loss would hurt most leaves the box soonest)")
    ap.add_argument("--max-per-pass", type=int, default=3,
                    help="carry at most this many archives per pass, 0 for no limit (default 3: "
                         "an install against a long backlog drains it a few at a time instead of "
                         "pushing hundreds of megabytes in one run)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    backups = Path(args.backups_dir)
    stamp_path = Path(args.stamp) if args.stamp else backups / ".last-offbox-upload.json"
    log_path = Path(args.log) if args.log else backups / ".offbox-carry.log"

    if not backups.is_dir():
        print("REFUSED: no backups directory at %s" % backups, file=sys.stderr)
        return 2
    dest_cmd = Path(args.dest_cmd) if args.dest_cmd else None
    verify_cmd = Path(args.verify_cmd) if args.verify_cmd else None
    if not args.dry_run:
        if dest_cmd is None or verify_cmd is None:
            print("REFUSED: no destination command and/or verify command given; "
                  "this carrier holds no credentials and does nothing without them", file=sys.stderr)
            return 2
        for label, path in (("destination", dest_cmd), ("verify", verify_cmd)):
            if not path.is_file() or not os.access(str(path), os.X_OK):
                print("REFUSED: the %s command %s is missing or not executable" % (label, path), file=sys.stderr)
                return 2

    archives, refusal = find_archives(backups)
    if refusal:
        print("REFUSED: %s" % refusal, file=sys.stderr)
        return 2
    carried = read_carried(log_path, stamp_path)
    pending = [a for a in archives if a.name not in carried]
    # find_archives sorts by path, which is oldest first; newest-first reverses it
    if args.order == "newest":
        pending = list(reversed(pending))
    backlog = len(pending)
    if args.max_per_pass and len(pending) > args.max_per_pass:
        pending = pending[:args.max_per_pass]

    summary = {
        "backups_dir": str(backups),
        "archives_on_box": len(archives),
        "already_carried": len(archives) - len(pending),
        "pending": [a.name for a in pending],
        "backlog_after_this_pass": max(0, backlog - len(pending)),
        "carried_this_pass": [],
        "dry_run": bool(args.dry_run),
    }

    if not pending:
        summary["result"] = "nothing to carry"
        if args.json:
            print(json.dumps(summary, indent=1))
        else:
            print("nothing to carry: %d archive(s) on the box, all recorded as carried" % len(archives))
        return 0

    # Verify every sidecar BEFORE uploading any of them: a pass that discovers a
    # bad archive halfway through would otherwise leave a partial carry behind.
    verified = {}
    for archive in pending:
        ok, detail = verify_sidecar(archive)
        if not ok:
            print("REFUSED: %s - %s; nothing uploaded, nothing stamped" % (archive.name, detail), file=sys.stderr)
            summary["result"] = "sidecar refused"
            summary["error"] = detail
            if args.json:
                print(json.dumps(summary, indent=1))
            return 3
        verified[archive.name] = detail

    if args.dry_run:
        for archive in pending:
            print("would carry %s (sidecar ok, %d bytes)" % (archive.name, archive.stat().st_size))
        summary["result"] = "dry run"
        if args.json:
            print(json.dumps(summary, indent=1))
        return 0

    uploaded_utc = now_utc()
    done = []
    for archive in pending:  # in --order order, capped by --max-per-pass
        ok, detail, ids = carry_one(archive, dest_cmd, verify_cmd)
        if not ok:
            print("FAILED: %s - %s; nothing stamped, nothing logged for this pass" % (archive.name, detail), file=sys.stderr)
            summary["result"] = "upload or verification failed"
            summary["error"] = detail
            summary["carried_this_pass"] = done
            if args.json:
                print(json.dumps(summary, indent=1))
            return 4
        done.append((archive, verified[archive.name], ids))

    # Stamp first (the newest archive carried), then the log lines, in that order.
    newest_archive, newest_sha, newest_ids = done[-1]
    write_stamp(stamp_path, newest_archive.name, newest_sha, newest_ids, uploaded_utc)
    append_log(log_path, [a.name for a, _, _ in done], uploaded_utc)

    summary["carried_this_pass"] = [a.name for a, _, _ in done]
    summary["stamped"] = newest_archive.name
    summary["stamp_utc"] = uploaded_utc
    summary["result"] = "carried"
    if args.json:
        print(json.dumps(summary, indent=1))
    else:
        print("carried %d archive(s), %s first: %s" % (len(done), args.order, ", ".join(a.name for a, _, _ in done)))
        if backlog > len(done):
            print("%d archive(s) still on the box to carry in later passes" % (backlog - len(done)))
        print("stamp %s written at %s; %d log line(s) appended" % (stamp_path, uploaded_utc, len(done)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
