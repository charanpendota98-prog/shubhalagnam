"""
WAVE 39 - BACKUP/RESTORE: anni data files ni okka ZIP lo export + safe import.
================================================================================
Core DB (backend/data_db.json: users/interests/payments/OTP/views) + anni
satellite state files (*.json/*.jsonl) kalipi okka zip. Crash ayina, server
marina — ee zip + code + .env unte anni 5 mins lo malli vastayi.

Step 10 (plan v2.3): the SQLite money DB (referral ledger) rides the same
zip — snapshotted consistently through the SQLite backup API (WAL-safe),
verified on BOTH sides (integrity_check + append-only triggers), restored
atomically with WAL sidecars cleared, and destructive restores (fewer
ledger entries than live) need the same explicit confirmation as core
count drops. The API-served archive OMITS the money DB entirely: it
carries device_hash ban values and wallet rows (fraud-gate doctrine).

- export_zip() -> (bytes, filename)
- auto_snapshot(tag) -> path (backend/backups/, last 10 keep)
- import_zip(bytes) -> {restored, skipped, pre_restore} (bounded archive + strict
  core-schema checks, destructive-count confirmation, pre-restore snapshot, atomic writes)
"""
import glob
import io
import json
import logging
import os
import sqlite3
import tempfile
import zipfile
from datetime import datetime

_log = logging.getLogger(__name__)

APP_MARKER = "mana-vivaha-backup"
BASE = os.path.dirname(os.path.abspath(__file__))
BACKUP_DIR = os.environ.get("MANA_VIVAHA_BACKUP_DIR", os.path.join(BASE, "backups"))
CANONICAL_DB = "data_db.json"   # zip lo core DB eppudu ee peru tho untundi


def _live_db_file() -> str:
    """🛡️ The ACTUAL core DB path the running app writes to (db_store.DB_FILE).

    Default = backend/data_db.json, but operators often point TSAP_DB_FILE at a
    persistent volume (e.g. /data/db.json) so the DB survives container
    rebuilds. The old backup globbed only `BASE/*.json`, which SILENTLY omitted
    the core DB whenever it lived outside the backend dir or had a different
    name — producing a zip that looked fine (meta.count>0) but could not
    restore the site. We now always resolve the real DB_FILE.
    """
    try:
        import db_store
        return os.path.abspath(getattr(db_store, "DB_FILE", "") or os.path.join(BASE, CANONICAL_DB))
    except Exception:
        return os.path.abspath(os.getenv("TSAP_DB_FILE") or os.path.join(BASE, CANONICAL_DB))
KEEP_SNAPS = 10
MAX_IMPORT_BYTES = 20 * 1024 * 1024
MAX_IMPORT_UNCOMPRESSED_BYTES = 128 * 1024 * 1024
MAX_IMPORT_ENTRIES = 512
CORE_COLLECTIONS = {
    "users": list,
    "interests": list,
    "payments": list,
    "otps": dict,
    "verified_phones": list,
    "views": list,
    "saves": list,
    "digest": list,
}
CORE_ROW_COLLECTIONS = ("users", "interests", "payments", "views", "saves", "digest")
CORE_STORAGE_FORMAT = "mana-vivaha-core-db-v1"


class RedactionRefused(RuntimeError):
    """The core database could not be redacted, so no API archive was served."""


class DestructiveRestoreRequired(ValueError):
    """Raised when a restore would reduce active core records without confirmation."""

    def __init__(self, decreases: dict, device_hash_redacted: bool = False):
        self.decreases = decreases
        self.device_hash_redacted = device_hash_redacted
        if device_hash_redacted:
            super().__init__(
                "the API-served archive carries no device hashes; restoring it "
                "permanently clears the hashes stored on live members/orders")
            return
        summary = ", ".join(
            "%s %s -> %s" % (name, values["current"], values["backup"])
            for name, values in decreases.items()
        )
        super().__init__("backup contains fewer core records than the active database (%s)" % summary)


def _validate_core_payload(payload: object) -> dict:
    """Reject incomplete/corrupt registration snapshots before touching live files."""
    if not isinstance(payload, dict):
        raise ValueError("core database must be a JSON object")
    missing = [name for name in CORE_COLLECTIONS if name not in payload]
    if missing:
        raise ValueError("core database is missing required collections: %s" % ", ".join(missing))
    wrong_types = [name for name, expected in CORE_COLLECTIONS.items()
                   if not isinstance(payload.get(name), expected)]
    if wrong_types:
        raise ValueError("core database has invalid collection types: %s" % ", ".join(wrong_types))
    if any(not isinstance(row, dict)
           for name in CORE_ROW_COLLECTIONS for row in payload[name]):
        raise ValueError("core database contains malformed collection rows")
    if any(not isinstance(phone, str) for phone in payload["verified_phones"]):
        raise ValueError("core database contains malformed verified-phone values")
    if any(not isinstance(phone, str) or not isinstance(record, dict)
           for phone, record in payload["otps"].items()):
        raise ValueError("core database contains malformed OTP state")

    seen_ids, seen_phones = set(), set()
    for row_number, profile in enumerate(payload["users"], start=1):
        if (profile.get("demo") is True or profile.get("is_demo") is True
                or profile.get("seed_source") or profile.get("source") == "demo_seed"
                or profile.get("profile_note") == "TSAP demo profile"
                or profile.get("inventory_status") or profile.get("seed")):
            raise ValueError("core database contains a demo/seed profile at row %d" % row_number)
        profile_id = str(profile.get("tsap_id") or "").strip().upper()
        if not profile_id or profile_id in seen_ids:
            raise ValueError("core database contains a missing/duplicate profile ID at row %d" % row_number)
        seen_ids.add(profile_id)
        phone = str(profile.get("phone") or "").strip()
        if phone and phone in seen_phones:
            raise ValueError("core database contains a duplicate profile phone at row %d" % row_number)
        if phone:
            seen_phones.add(phone)

    has_records = any(bool(payload[name]) for name in CORE_COLLECTIONS)
    if not has_records and payload.get("storage_format") != CORE_STORAGE_FORMAT:
        raise ValueError("empty core database is missing its initialization marker")
    return {name: len(payload[name]) for name in CORE_COLLECTIONS}


def _best_effort_core_counts(payload: object) -> dict:
    """Extract safe counts from a readable legacy store even if some fields are damaged."""
    if not isinstance(payload, dict):
        return {}
    counts = {}
    for name, expected in CORE_COLLECTIONS.items():
        value = payload.get(name)
        if isinstance(value, expected):
            counts[name] = len(value)
    return counts


def _state_root() -> str:
    """Resolve the configured runtime-state directory (legacy default: app dir)."""
    return os.path.abspath(os.getenv("MANA_VIVAHA_STATE_DIR") or BASE)


def _creator_campaign_file() -> str:
    import referral
    return os.path.abspath(referral.STATE_FILE + ".campaigns.json")


def _money_db_file() -> str:
    """The SQLite money DB (referral ledger, plan v2.3). Env-configurable like
    the core DB; resolve the LIVE path on every call, never a cached guess."""
    import referral_ledger as RL
    return os.path.abspath(RL.LEDGER_FILE)


# Append-only armour: trigger name -> the table it must protect (Arena #294:
# a same-named trigger on a dummy table must NOT pass verification).
_MONEY_REQUIRED_TRIGGERS = {
    "entries_no_update": "entries", "entries_no_delete": "entries",
    "entitlements_no_update": "entitlements", "entitlements_no_delete": "entitlements",
    "webhook_inbox_no_update": "webhook_inbox", "webhook_inbox_no_delete": "webhook_inbox",
}
_MONEY_REQUIRED_TABLES = ("entries", "entitlements", "webhook_inbox")
# Minimum entries schema (plan v2.3). Additive migrations stay verifiable:
# a restored DB may carry MORE columns, never fewer.
_MONEY_ENTRIES_COLUMNS = {
    "id", "key", "type", "member", "counterparty", "amount_paise",
    "achievement_n", "generation", "provider", "payment_id", "settled_at",
    "available_at", "holdback_at", "created_at", "meta",
}


def _verify_money_db(path: str) -> int:
    """integrity_check + expected schema + append-only armour on the right
    tables; returns the entries count. Raises ValueError on a structurally
    wrong DB; sqlite3.DatabaseError propagates for a non-SQLite file."""
    conn = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    try:
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("money DB failed integrity_check")
        tables = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        missing_tables = [t for t in _MONEY_REQUIRED_TABLES if t not in tables]
        if missing_tables:
            raise ValueError("money DB missing tables: %s" % ",".join(missing_tables))
        columns = {r[1] for r in conn.execute("PRAGMA table_info(entries)").fetchall()}
        missing_cols = sorted(_MONEY_ENTRIES_COLUMNS - columns)
        if missing_cols:
            raise ValueError("money DB entries missing columns: %s" % ",".join(missing_cols))
        triggers = {r[0]: r[1] for r in conn.execute(
            "SELECT name, tbl_name FROM sqlite_master WHERE type='trigger'").fetchall()}
        bad = [t for t, tbl in _MONEY_REQUIRED_TRIGGERS.items()
               if triggers.get(t) != tbl]
        if bad:
            raise ValueError("money DB missing append-only triggers: %s" % ",".join(bad))
        return int(conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0])
    finally:
        conn.close()


def _money_db_snapshot_bytes():
    """Consistent snapshot of the live money DB through the SQLite backup API
    (safe under WAL while the app writes). None when the ledger was never
    created on this install (no referral activity yet). A snapshot that
    fails verification aborts the export: never archive a money DB we
    could not restore."""
    src_file = _money_db_file()
    if not os.path.isfile(src_file):
        return None
    fd, tmp = tempfile.mkstemp(prefix=".ledger-snapshot-", suffix=".sqlite3")
    os.close(fd)
    try:
        try:
            src = sqlite3.connect("file:%s?mode=ro" % src_file, uri=True)
            try:
                dst = sqlite3.connect(tmp)
                try:
                    src.backup(dst)
                finally:
                    dst.close()
            finally:
                src.close()
            _verify_money_db(tmp)
        except (ValueError, sqlite3.DatabaseError) as exc:
            # A damaged live ledger must not kill the WHOLE backup (Arena
            # #294): the rest of state still exports, the member is omitted,
            # and restore treats the damaged file as uncountable/preserved.
            _log.warning("referral ledger unreadable; omitted from export: %s", exc)
            return None
        with open(tmp, "rb") as f:
            return f.read()
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def state_files() -> list:
    """List runtime JSON stores from the configured state directory only.

    When production uses an external durable state volume, bundling JSON files
    from the replaceable application image could back up stale fixtures instead
    of the live stores. Keep the legacy app-directory behavior only when no
    state directory is explicitly configured.
    """
    root = _state_root()
    out = []
    for pat in ("*.json", "*.jsonl"):
        for fp in glob.glob(os.path.join(root, pat)):
            bn = os.path.basename(fp)
            if bn.endswith(".tmp") or ".tmp" in bn:
                continue
            out.append(fp)
    # Creator campaigns follow the explicitly configured referral store, which
    # may be outside STATE_DIR. Export its actual durable file, not an image copy.
    campaign = _creator_campaign_file()
    if os.path.isfile(campaign):
        out = [fp for fp in out if os.path.basename(fp) != os.path.basename(campaign)]
        out.append(campaign)
    return sorted(out)


def _stamp() -> str:
    # Microseconds avoid silently overwriting two sensitive snapshots created in
    # the same second (for example startup and pre-restore snapshots).
    return datetime.now().strftime("%Y%m%d-%H%M%S-%f")


def export_zip() -> tuple:
    files = state_files()
    meta_files = {}
    buf = io.BytesIO()
    db_file = _live_db_file()
    db_in_base = os.path.abspath(db_file) == os.path.join(BASE, CANONICAL_DB)
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for fp in files:
            bn = os.path.basename(fp)
            # 🛡️ If the live DB sits in BASE under a NON-canonical name (e.g.
            # TSAP_DB_FILE=BASE/live.json), the glob already added it as
            # `live.json`; skip that duplicate — we re-add it canonically below
            # so import (which requires "data_db.json") always finds the core.
            if not db_in_base and (os.path.abspath(fp) == db_file or bn == CANONICAL_DB):
                # An external DB_FILE is the source of truth. Do not let a stale
                # backend/data_db.json occupy the canonical archive name first.
                continue
            with open(fp, "rb") as f:
                blob = f.read()
            z.writestr(bn, blob)
            meta_files[bn] = len(blob)
        # 🛡️ GUARANTEE the live core DB is in the zip under the canonical name,
        # even when TSAP_DB_FILE points outside the backend dir (persistent
        # volume). Without this the backup silently omits the whole database.
        if CANONICAL_DB not in meta_files:
            try:
                with open(db_file, "rb") as f:
                    blob = f.read()
            except OSError as exc:
                # Never label an empty/corrupt placeholder as a complete backup:
                # an owner could otherwise restore it over real registrations.
                raise RuntimeError(
                    "configured core database is unavailable; refusing to export an incomplete backup"
                ) from exc
            z.writestr(CANONICAL_DB, blob)
            meta_files[CANONICAL_DB] = len(blob)
        # Step 10: the SQLite money DB rides the same archive (consistent
        # snapshot, restore-verified). Absent only before any referral
        # activity; the meta flag makes that explicit, never silent.
        money_name = os.path.basename(_money_db_file())
        money_snap = _money_db_snapshot_bytes()
        if money_snap is not None:
            z.writestr(money_name, money_snap)
            meta_files[money_name] = len(money_snap)
        meta = {"app": APP_MARKER, "at": datetime.now().isoformat(timespec="seconds"),
                "files": meta_files, "count": len(meta_files),
                "db_file": db_file, "db_canonical": CANONICAL_DB,
                "money_db": {"name": money_name, "archived": money_snap is not None}}
        z.writestr("meta.json", json.dumps(meta, ensure_ascii=False, indent=1))
    return buf.getvalue(), "mana-vivaha-backup-%s.zip" % _stamp()


def _redact_device_hashes(node):
    """Recursively strip device_hash from every JSON object. The fraud
    gate's same-device material is never API output (Arena PR #269)."""
    if isinstance(node, dict):
        return {k: _redact_device_hashes(v) for k, v in node.items()
                if k != "device_hash"}
    if isinstance(node, list):
        return [_redact_device_hashes(v) for v in node]
    return node


def export_zip_api() -> tuple:
    """API-served variant of export_zip(). /api/admin/backup/export is an
    HTTP response, so its archive redacts device_hash from every JSON
    state file (member profiles and payment orders included) and FAILS
    CLOSED: an entry that still carries a hash after redaction is never
    written - the core database aborts the export (the route maps that to
    503), any other entry is omitted from the archive and from meta. The
    meta flag makes a restore from a redacted archive require the
    destructive-restore confirmation (it cannot carry the hashes back).
    Internal snapshots (auto_snapshot / pre-restore) keep full fidelity:
    a restore must get the real bytes."""
    blob, name = export_zip()
    src = zipfile.ZipFile(io.BytesIO(blob))
    buf = io.BytesIO()
    new_sizes = {}
    omitted = set()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        money_name = os.path.basename(_money_db_file())
        for info in src.infolist():
            fname = info.filename
            if fname == money_name:
                # The money DB carries device_hash ban values and wallet
                # rows: never API output (fraud-gate doctrine). Internal
                # snapshots keep it; the API archive omits it entirely.
                omitted.add(fname)
                continue
            data = src.read(fname)
            if fname.endswith(".json") and fname != "meta.json":
                try:
                    data = json.dumps(
                        _redact_device_hashes(json.loads(data.decode("utf-8"))),
                        ensure_ascii=False, indent=1).encode("utf-8")
                except (ValueError, UnicodeDecodeError, RecursionError):
                    # Unparseable entry (damaged, hand-edited or hostile):
                    # redaction cannot be verified, so the entry NEVER ships.
                    # No content matching here (Arena PR #269 round 6):
                    # escaped spellings ("\u0064evice_hash") would bypass a
                    # byte check, and member text may legitimately contain
                    # the word. The core database aborts the export instead.
                    if fname == CANONICAL_DB:
                        raise RedactionRefused(
                            "core database could not be redacted; refusing to export over the API")
                    omitted.add(fname)
                    _log.warning("backup export omitted unredactable JSON entry: %s", fname)
                    continue
            elif fname.endswith(".jsonl"):
                # state_files() archives *.jsonl too (Arena PR #269 round 3):
                # redact every line that parses as JSON; a torn or hostile
                # line is DROPPED (round 6: raw passthrough could carry an
                # escaped hash). Blank lines keep their exact bytes so clean
                # files round-trip. Split on "\n" only: splitlines() also
                # cuts U+2028/U+2029, which would smuggle a hash past the
                # filter.
                try:
                    text = data.decode("utf-8")
                except UnicodeDecodeError:
                    if fname == CANONICAL_DB:
                        raise RedactionRefused(
                            "core database could not be redacted; refusing to export over the API")
                    omitted.add(fname)
                    _log.warning("backup export omitted undecodable JSONL entry: %s", fname)
                    continue
                dropped = 0
                out = []
                for piece in text.split("\n"):
                    core = piece[:-1] if piece.endswith("\r") else piece
                    ending = "\r" if piece.endswith("\r") else ""
                    if core.strip():
                        try:
                            core = json.dumps(
                                _redact_device_hashes(json.loads(core)),
                                ensure_ascii=False)
                        except (ValueError, RecursionError):
                            dropped += 1
                            continue
                    out.append(core + ending)
                if dropped:
                    _log.warning("backup export dropped %d unredactable JSONL line(s) from %s",
                                 dropped, fname)
                data = "\n".join(out).encode("utf-8")
            if fname == "meta.json":
                try:
                    meta = json.loads(data.decode("utf-8"))
                    meta["files"] = {k: new_sizes.get(k, v)
                                     for k, v in (meta.get("files") or {}).items()
                                     if k not in omitted}
                    meta["count"] = len(meta["files"])
                    if omitted:
                        meta["omitted_files"] = sorted(omitted)
                    money_meta = meta.get("money_db")
                    if isinstance(money_meta, dict) and money_meta.get("name") in omitted:
                        # The manifest must not claim an omitted member was
                        # archived (Arena #294): contents and meta agree.
                        meta["money_db"] = {"name": money_meta.get("name"),
                                            "archived": False, "omitted": True}
                    meta["device_hash_redacted"] = True
                    data = json.dumps(meta, ensure_ascii=False, indent=1).encode("utf-8")
                except (ValueError, UnicodeDecodeError):
                    pass
            z.writestr(fname, data)
            new_sizes[fname] = len(data)
    return buf.getvalue(), name


def auto_snapshot(tag="auto") -> str:
    os.makedirs(BACKUP_DIR, mode=0o700, exist_ok=True)
    # Backups contain personal and payment-related data. Keep snapshots private
    # even when the process umask or a pre-existing directory is permissive.
    os.chmod(BACKUP_DIR, 0o700)
    blob, name = export_zip()
    safe_tag = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in str(tag)) or "auto"
    path = os.path.join(BACKUP_DIR, "%s-%s" % (safe_tag, name))
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(blob)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        if os.name == "posix":
            try:
                directory_fd = os.open(BACKUP_DIR, os.O_RDONLY)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
            except OSError:
                pass
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    snaps = sorted(glob.glob(os.path.join(BACKUP_DIR, "*.zip")), key=os.path.getmtime)
    for old in snaps[:max(0, len(snaps) - KEEP_SNAPS)]:
        try:
            os.remove(old)
        except OSError:
            pass
    return path


def _read_bounded(zf: zipfile.ZipFile, info: zipfile.ZipInfo, limit: int) -> bytes:
    """Read one member incrementally and cap actual decompressed bytes."""
    if limit < 0:
        raise ValueError("backup exceeds uncompressed size limit")
    out = bytearray()
    with zf.open(info, "r") as member:
        while True:
            chunk = member.read(min(64 * 1024, limit - len(out) + 1))
            if not chunk:
                return bytes(out)
            out.extend(chunk)
            if len(out) > limit:
                raise ValueError("backup exceeds uncompressed size limit")


def _install_money_db(blob: bytes, dest: str) -> None:
    """Install a validated money DB without orphaning live connections
    (Arena #294).

    A healthy live DB is restored IN PLACE through the SQLite backup API:
    one destination transaction (pages=-1), same inode, so connections the
    app already holds keep working and see the restored content — a path
    swap would strand them on a nameless old inode and silently lose their
    next commit. A missing or unreadable live DB is replaced atomically;
    a damaged live file is preserved next to it for forensics, never
    silently overwritten, and stale WAL sidecars are removed only on this
    fresh-install path (in-place restore keeps WAL consistent by
    construction)."""
    fd, src_tmp = tempfile.mkstemp(prefix=".ledger-restore-src-", suffix=".sqlite3")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(blob)
        live_ok = False
        if os.path.isfile(dest):
            try:
                _verify_money_db(dest)
                live_ok = True
            except (ValueError, sqlite3.DatabaseError):
                live_ok = False
        if live_ok:
            src = sqlite3.connect("file:%s?mode=ro" % src_tmp, uri=True)
            try:
                dst = sqlite3.connect(dest)
                try:
                    dst.execute("PRAGMA busy_timeout=10000")
                    src.backup(dst)  # one destination transaction
                finally:
                    dst.close()
            finally:
                src.close()
            return
        if os.path.isfile(dest):
            damaged = "%s.damaged-%s" % (dest, _stamp())
            os.replace(dest, damaged)
            _log.warning("unreadable referral ledger preserved as %s", damaged)
        for suffix in ("-wal", "-shm"):
            try:
                os.unlink(dest + suffix)
            except OSError:
                pass
        dest_dir = os.path.dirname(os.path.abspath(dest))
        os.makedirs(dest_dir, mode=0o700, exist_ok=True)
        fd2, tmp = tempfile.mkstemp(
            prefix=".%s.restore-" % os.path.basename(dest), suffix=".tmp", dir=dest_dir)
        try:
            if hasattr(os, "fchmod"):
                os.fchmod(fd2, 0o600)
            with os.fdopen(fd2, "wb") as f:
                fd2 = None
                f.write(blob)
                f.flush()
                os.fsync(f.fileno())
            os.chmod(tmp, 0o600)
            os.replace(tmp, dest)
            tmp = None
            if os.name == "posix":
                try:
                    dir_fd = os.open(dest_dir, os.O_RDONLY)
                    try:
                        os.fsync(dir_fd)
                    finally:
                        os.close(dir_fd)
                except OSError:
                    pass
        except Exception:
            if fd2 is not None:
                try:
                    os.close(fd2)
                except OSError:
                    pass
            if tmp is not None:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
            raise
    finally:
        try:
            os.unlink(src_tmp)
        except OSError:
            pass


def import_zip(data: bytes, *, allow_destructive: bool = False,
               current_counts: dict | None = None) -> dict:
    if not data or len(data) > MAX_IMPORT_BYTES:
        raise ValueError("bad size (empty or >20MB)")
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except Exception:
        raise ValueError("not a zip file") from None

    infos = zf.infolist()
    if len(infos) > MAX_IMPORT_ENTRIES:
        raise ValueError("too many archive entries")
    names = [info.filename for info in infos]
    if len(names) != len(set(names)):
        raise ValueError("duplicate archive entries")
    if any(info.flag_bits & 0x1 for info in infos):
        raise ValueError("encrypted archive entries are not supported")
    if any(info.file_size < 0 for info in infos):
        raise ValueError("invalid archive entry size")
    if sum(info.file_size for info in infos) > MAX_IMPORT_UNCOMPRESSED_BYTES:
        raise ValueError("backup exceeds uncompressed size limit")

    by_name = {info.filename: info for info in infos}
    if "meta.json" not in by_name:
        raise ValueError("meta.json ledu — mana backup file kadu")
    try:
        meta_blob = _read_bounded(zf, by_name["meta.json"], MAX_IMPORT_UNCOMPRESSED_BYTES)
        meta = json.loads(meta_blob.decode("utf-8"))
    except Exception:
        raise ValueError("meta.json corrupt") from None
    if not isinstance(meta, dict):
        raise ValueError("meta.json must be an object")
    if meta.get("app") != APP_MARKER:
        raise ValueError("vere app backup — reject")
    if "data_db.json" not in by_name:
        raise ValueError("data_db.json ledu — incomplete backup")
    if meta.get("device_hash_redacted") and not allow_destructive:
        # The API-served archive deliberately carries no device hashes; a
        # restore cannot bring them back, so it takes the same explicit
        # second confirmation as a destructive restore (Arena PR #269).
        raise DestructiveRestoreRequired({}, device_hash_redacted=True)

    restored, skipped, validated = [], [], {}
    actual_uncompressed = len(meta_blob)
    incoming_core_counts = None
    # Step 10: the money DB member is validated as a restorable SQLite BEFORE
    # anything is installed. A corrupt or unarmoured member refuses the whole
    # restore (money never half-restores); archives from before step 10
    # simply have no member and skip this path.
    # The member is found by the meta-recorded SOURCE name (validated as a
    # bare filename: meta is archive-supplied, never trusted), falling back
    # to the current configured basename for archives without the flag
    # (Arena #294: the configured filename can change between backup and
    # restore; the install destination is ALWAYS the current live path).
    money_name = os.path.basename(_money_db_file())
    money_meta = meta.get("money_db")
    meta_money_name = money_meta.get("name") if isinstance(money_meta, dict) else None
    if meta_money_name:
        if (not isinstance(meta_money_name, str)
                or meta_money_name != os.path.basename(meta_money_name)
                or meta_money_name in ("", ".", "..")):
            raise ValueError("unsafe money_db name in meta — restore refused")
        money_member = meta_money_name
    else:
        money_member = money_name
    money_blob = None
    money_entries = 0
    if money_member in by_name:
        money_blob = _read_bounded(
            zf, by_name[money_member], MAX_IMPORT_UNCOMPRESSED_BYTES - actual_uncompressed)
        actual_uncompressed += len(money_blob)
        fd, tmp_money = tempfile.mkstemp(prefix=".ledger-import-", suffix=".sqlite3")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(money_blob)
            try:
                money_entries = _verify_money_db(tmp_money)
            except (ValueError, sqlite3.DatabaseError):
                raise ValueError("referral ledger sqlite invalid — restore refused") from None
        finally:
            try:
                os.unlink(tmp_money)
            except OSError:
                pass
    for info in infos:
        name = info.filename
        if name == "meta.json" or "/" in name or "\\" in name or name.startswith("."):
            continue
        if name == money_member:
            continue
        if not (name.endswith(".json") or name.endswith(".jsonl")):
            skipped.append(name)
            continue
        try:
            blob = _read_bounded(zf, info, MAX_IMPORT_UNCOMPRESSED_BYTES - actual_uncompressed)
        except ValueError:
            raise
        except Exception:
            skipped.append(name)
            continue
        actual_uncompressed += len(blob)
        try:
            if name.endswith(".json"):
                parsed = json.loads(blob.decode("utf-8"))
                if name == CANONICAL_DB:
                    incoming_core_counts = _validate_core_payload(parsed)
            else:
                for line in blob.decode("utf-8").splitlines():
                    if line.strip():
                        json.loads(line)
        except Exception as exc:
            if name == CANONICAL_DB:
                raise ValueError("data_db.json invalid: %s" % str(exc)[:180]) from None
            skipped.append(name)
            continue
        restored.append(name)
        validated[name] = blob

    if CANONICAL_DB not in validated or incoming_core_counts is None:
        raise ValueError("data_db.json corrupt or invalid — restore refused")
    if not restored:
        raise ValueError("emi restore cheyyadaniki ledu")

    db_file = _live_db_file()
    baseline_counts = {}
    try:
        with open(db_file, encoding="utf-8") as handle:
            live_payload = json.load(handle)
        baseline_counts.update(_best_effort_core_counts(live_payload))
    except Exception:
        # A verified backup may be the recovery path for a damaged live file.
        # The caller also supplies active in-memory counts when the API is used.
        pass
    if isinstance(current_counts, dict):
        for name in CORE_COLLECTIONS:
            value = current_counts.get(name)
            if isinstance(value, int) and value >= 0:
                baseline_counts[name] = max(baseline_counts.get(name, 0), value)

    decreases = {
        name: {"current": baseline_counts[name], "backup": incoming_core_counts[name]}
        for name in CORE_COLLECTIONS
        if name in baseline_counts and incoming_core_counts[name] < baseline_counts[name]
    }
    if decreases and not allow_destructive:
        raise DestructiveRestoreRequired(decreases)
    if money_blob is not None:
        # Restoring a money DB with FEWER ledger entries than live is the
        # same class of destructive as a core count drop: explicit second
        # confirmation. A damaged live DB is what restore exists for.
        live_money = _money_db_file()
        live_entries = None
        if os.path.isfile(live_money):
            try:
                live_entries = _verify_money_db(live_money)
            except (ValueError, sqlite3.DatabaseError):
                # A damaged live DB is what restore exists for: uncountable,
                # never a blocker (Arena #294).
                live_entries = None
        if live_entries is not None and money_entries < live_entries \
                and not allow_destructive:
            raise DestructiveRestoreRequired(
                {"referral_ledger_entries": {"current": live_entries, "backup": money_entries}})

    # Snapshot is made only after the archive is fully validated and any
    # reduction in the active core store has been explicitly confirmed.
    pre = auto_snapshot("pre-restore")
    # Install satellite JSON first, then the money DB, and the core database
    # last. If an I/O error interrupts restore, the current registration
    # store remains authoritative.
    if money_blob is not None:
        validated[money_member] = money_blob
        restored.append(money_member)
    write_order = ([name for name in restored if name not in (CANONICAL_DB, money_member)]
                   + ([money_member] if money_blob is not None else [])
                   + [CANONICAL_DB])
    for name in write_order:
        # 🛡️ Core DB ni the configured DB_FILE ki restore cheyyali (BASE ki kaadu)
        # — TSAP_DB_FILE persistent volume ki set chesi unte, BASE/data_db.json
        # lo write cheste running app dani ni chadavadu (restore vyarham).
        # Same for the money DB: MANA_VIVAHA_REFERRAL_LEDGER_FILE ki.
        dest = (db_file if name == CANONICAL_DB else _money_db_file()
                if name == money_member else _creator_campaign_file()
                if name == os.path.basename(_creator_campaign_file()) else os.path.join(_state_root(), name))
        if name == money_member:
            _install_money_db(validated[name], dest)
            continue
        dest_dir = os.path.dirname(os.path.abspath(dest))
        os.makedirs(dest_dir, mode=0o700, exist_ok=True)
        fd, tmp = tempfile.mkstemp(
            prefix=".%s.restore-" % os.path.basename(dest), suffix=".tmp", dir=dest_dir
        )
        try:
            if hasattr(os, "fchmod"):
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as f:
                fd = None
                f.write(validated[name])
                f.flush()
                os.fsync(f.fileno())
            # State archives can contain contact/payment data. Restore files
            # privately, including the token-revocation index.
            os.chmod(tmp, 0o600)
            os.replace(tmp, dest)
            tmp = None
            if os.name == "posix":
                try:
                    dir_fd = os.open(dest_dir, os.O_RDONLY)
                    try:
                        os.fsync(dir_fd)
                    finally:
                        os.close(dir_fd)
                except OSError:
                    pass
        except Exception:
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
            if tmp is not None:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
            raise
    return {"restored": restored, "skipped": skipped,
            "pre_restore": os.path.basename(pre), "db_file": db_file,
            "core_counts": incoming_core_counts,
            "money_db_entries": money_entries if money_blob is not None else None,
            "destructive_restore": bool(decreases)}
