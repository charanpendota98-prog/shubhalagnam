"""Shared production validation. Importing this module never starts the application.

Configuration checks are not delivery tests, backup verification or permission to deploy.
"""
from __future__ import annotations
import os, json, secrets
from typing import Optional, Dict
from db_store import STORAGE_FORMAT

# What a box may call itself. Everything outside these two lists is refused:
# an unrecognised value is a typo, and a typo must not silently downgrade a box.
PRODUCTION_ENV_NAMES = {"production", "prod", "live"}
NON_PRODUCTION_ENV_NAMES = {"development", "test", "ci"}


def classify_environment(env) -> str:
    """Say what kind of box this is, or refuse to guess.

    Absence used to mean "not production": a deployment that forgot APP_ENV
    skipped storage validation, the operator-config gate and the secret-length
    gate, came up as a non-production instance and looked healthy. The check that
    exists to refuse that could never run, because it was inside the production
    branch. Absence now means "unknown", and unknown refuses.
    """
    raw = str(env.get("APP_ENV", "")).strip().lower()
    if not raw:
        raise RuntimeError(
            "APP_ENV is not set, so this process cannot say what kind of deployment it is. "
            "Set APP_ENV=production for a live deployment, or APP_ENV=development "
            "(test and ci are also accepted) for anything else. Refusing to start: an "
            "unset APP_ENV used to mean 'not production', which silently skipped storage, "
            "operator-config and secret validation.")
    if raw in PRODUCTION_ENV_NAMES:
        return "production"
    if raw in NON_PRODUCTION_ENV_NAMES:
        return "non-production"
    raise RuntimeError(
        "APP_ENV=%r is not a recognised environment. Use production, prod or live for a "
        "live deployment, or development, test or ci for anything else." % raw)


def is_synthetic_profile(profile: Optional[Dict]) -> bool:
    """Recognize legacy fixtures so they cannot enter member-facing data paths."""
    if not isinstance(profile, dict):
        return True
    return bool(
        profile.get("demo") is True or profile.get("is_demo") is True
        or profile.get("seed_source") or profile.get("source") == "demo_seed"
        or profile.get("profile_note") == "TSAP demo profile"
        or profile.get("inventory_status") or profile.get("seed")
    )

def assert_paths_outside_code(paths, *, code_dir, environment=None, env=None) -> None:
    """Refuse a production process whose data lives inside its own code.

    Every store in this tree falls back to a path next to the module when its
    environment variable is missing (db_store.py:18, quality.py:32, referral.py:101,
    ads.py:29, main.py:6847 and main.py:7002 among them). That fallback is what
    turned a configuration accident into a writable release tree: with the
    production variables missing, the process's write target was the directory it
    executes from, and on a host where that user can restart the process, editing
    a file it runs is persistence without any privilege escalation.

    Development keeps the local fallback, and should: a laptop has no durable
    volume. Production refuses.
    """
    environment = environment or classify_environment(env or os.environ)
    if environment != "production":
        return
    code = os.path.realpath(code_dir)
    offending = []
    for label, value, _is_directory in paths:
        if not value:
            continue
        resolved = os.path.realpath(value)
        try:
            inside = os.path.commonpath((code, resolved)) == code
        except ValueError:
            inside = False
        if inside:
            offending.append("%s -> %s" % (label, resolved))
    if offending:
        raise RuntimeError(
            "Production data paths resolve inside the code directory (%s): %s. A writable "
            "release tree is persistence: the process could edit the file it runs. Set the "
            "environment variable that names each store so it points at the durable volume."
            % (code, "; ".join(sorted(offending))))


def validate_storage(paths, token_path: str) -> dict:
    """Fail closed unless every durable store/media path is on the mounted data root."""
    root_value = os.getenv("MANA_VIVAHA_PERSISTENT_ROOT", "").strip()
    state_value = os.getenv("MANA_VIVAHA_STATE_DIR", "").strip()
    if not root_value or not os.path.isabs(root_value):
        raise RuntimeError("MANA_VIVAHA_PERSISTENT_ROOT must be an absolute durable-volume path")
    if not state_value or not os.path.isabs(state_value):
        raise RuntimeError("MANA_VIVAHA_STATE_DIR must be an absolute durable state path")

    root = os.path.realpath(root_value)
    state_root = os.path.realpath(state_value)
    if root == "/" or root == "/tmp" or root.startswith("/tmp/"):
        raise RuntimeError(
            "Production persistence cannot use the container root or ephemeral /tmp "
            "(MANA_VIVAHA_PERSISTENT_ROOT=%s, which resolves to %s). /tmp is cleared on reboot, "
            "so a store there is "
            "not a store. Point MANA_VIVAHA_PERSISTENT_ROOT, MANA_VIVAHA_STATE_DIR and "
            "TSAP_DB_FILE at a durable directory that survives a restart, such as "
            "/home/<user>/manavivaha-data, then start again." % (root_value, root))
    try:
        token_state_is_backed_up = os.path.commonpath((state_root, os.path.realpath(token_path))) == state_root
    except ValueError:
        token_state_is_backed_up = False
    if not token_state_is_backed_up:
        raise RuntimeError("Production token-revocation state must be inside MANA_VIVAHA_STATE_DIR for durable backup")


    writable_dirs = {root}
    for label, value, is_directory in paths:
        if not value or not os.path.isabs(value):
            raise RuntimeError(f"Production storage path for {label} must be absolute and configured")
        resolved = os.path.realpath(value)
        try:
            within_root = os.path.commonpath((root, resolved)) == root
        except ValueError:
            within_root = False
        if not within_root:
            raise RuntimeError(f"Production storage path for {label} is outside the durable volume")
        target_dir = resolved if is_directory else os.path.dirname(resolved)
        os.makedirs(target_dir, mode=0o700, exist_ok=True)
        writable_dirs.add(target_dir)

    for directory in writable_dirs:
        try:
            probe = os.path.join(directory, ".mana-vivaha-write-check-" + secrets.token_hex(8))
            fd = os.open(probe, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
            os.unlink(probe)
        except OSError as exc:
            raise RuntimeError(f"Production data volume is not writable: {directory}") from exc

    return {"root": root, "durable_paths": len(paths)}

def validate_core_database(db_path: str) -> dict:
    """Validate the core registration store before any production workers start.

    A missing/corrupt/incomplete store is never interpreted as an empty database.
    A genuinely new installation must use the separate one-shot bootstrap command;
    ordinary server startup can never initialize or authorize an empty replacement volume.
    """
    path = os.path.abspath(db_path)
    collections = {
        "users": list,
        "interests": list,
        "payments": list,
        "otps": dict,
        "verified_phones": list,
        "views": list,
        "saves": list,
        "digest": list,
    }

    def _read_store() -> dict:
        try:
            with open(path, encoding="utf-8") as handle:
                value = json.load(handle)
        except OSError as exc:
            # A permission or I/O failure is not corruption, and telling someone to restore a backup here
            # would invite them to overwrite a perfectly good store with an older one. Name the errno so
            # the first reader knows which of the two problems they actually have.
            raise RuntimeError(
                "Production core database cannot be read at %s: %s (errno %s). This is a permission or I/O "
                "problem, not corruption: check the file's owner, group and mode, and the traverse permission "
                "on its directory, before doing anything else. Do not restore a backup for this."
                % (path, exc.strerror or exc, exc.errno)
            ) from exc
        except Exception as exc:
            raise RuntimeError(
                "Production core database is unreadable or corrupt; preserve the file and restore a verified backup"
            ) from exc
        if not isinstance(value, dict):
            raise RuntimeError("Production core database must be a JSON object; file was not modified")
        missing = [key for key in collections if key not in value]
        if missing:
            raise RuntimeError(
                "Production core database is missing required fields (%s); preserve it and migrate/restore a verified backup"
                % ", ".join(missing)
            )
        wrong_types = [key for key, expected in collections.items() if not isinstance(value.get(key), expected)]
        if wrong_types:
            raise RuntimeError(
                "Production core database has invalid collection types (%s); file was not modified"
                % ", ".join(wrong_types)
            )
        if any(not isinstance(row, dict) for key in ("users", "interests", "payments", "views", "saves", "digest")
               for row in value[key]):
            raise RuntimeError("Production core database contains malformed rows; file was not modified")
        if any(not isinstance(phone, str) for phone in value["verified_phones"]):
            raise RuntimeError("Production core database contains malformed verified-phone values; file was not modified")
        if any(not isinstance(phone, str) or not isinstance(record, dict)
               for phone, record in value["otps"].items()):
            raise RuntimeError("Production core database contains malformed OTP state; file was not modified")
        return value

    if not os.path.exists(path):
        raise RuntimeError(
            "Production core database is missing at %s; startup is blocked to protect registrations. "
            "Restore the existing database, or use bootstrap_core_db.py --confirm-new-install only "
            "for a verified brand-new installation" % path
        )

    payload = _read_store()
    has_records = any(bool(payload[key]) for key in collections)
    if not has_records and payload.get("storage_format") != STORAGE_FORMAT:
        raise RuntimeError(
            "Production core database is empty and has no initialization marker; startup is blocked. "
            "After a verified backup, use the one-shot --confirm-existing-empty command only if every collection is truly empty"
        )

    seen_ids = set()
    seen_phones = set()
    for row_number, profile in enumerate(payload["users"], start=1):
        if not isinstance(profile, dict):
            raise RuntimeError("Production profile row %d is malformed; no records were discarded" % row_number)
        if is_synthetic_profile(profile):
            raise RuntimeError(
                "Production database contains a demo/seed profile at row %d; review it offline without deleting real registrations"
                % row_number
            )
        tsap_id = str(profile.get("tsap_id") or "").strip().upper()
        if not tsap_id or tsap_id in seen_ids:
            raise RuntimeError(
                "Production database contains a missing/duplicate profile ID at row %d; no records were discarded"
                % row_number
            )
        seen_ids.add(tsap_id)
        phone = str(profile.get("phone") or "").strip()
        if phone and phone in seen_phones:
            raise RuntimeError(
                "Production database contains a duplicate profile phone at row %d; no records were discarded"
                % row_number
            )
        if phone:
            seen_phones.add(phone)

    return {"file": path, "users": len(payload["users"]), "has_records": has_records}

# Deployment path resolution mirrors module defaults. Startup passes its actual
# module-resolved values; parity tests compare this manifest with that list.
def inventory_mismatches(storage_paths, gate_paths):
    """Labels that one storage inventory names and the other does not.

    THE SAME DURABLE PATHS ARE WRITTEN DOWN TWICE. main.py's _production_storage_paths is what the
    app reports and what the restore path reads; configured_paths below is what the boot gate
    checks. Two hand-maintained lists drift, and the drift is silent in the direction that matters:
    a path the GATE does not know about is a path whose loss no boot will refuse, so the protection
    exists and the code that would defend it does not know it is there.

    That is exactly what happened to the member audit trail. MANA_VIVAHA_MEMBER_AUDIT_FILE was set
    on the box on 2026-12-26 and pointed into the stores directory, and neither list carried the
    path until the same day, so a release could have lost the trail of who deleted a member with
    every check green. This function is the assertion between the two lists; the test that calls it
    fails on that shape, and was proved to fail by removing the entry again.

    Returns a list of (label, why) pairs, empty when the two agree.
    """
    a = {label for label, _path, _is_dir in storage_paths}
    b = {label for label, _path, _is_dir in gate_paths}
    out = []
    for label in sorted(a - b):
        out.append((label, "named by main.py's storage inventory, unknown to the boot gate"))
    for label in sorted(b - a):
        out.append((label, "named by the boot gate, absent from main.py's storage inventory"))
    return out


def configured_paths(env):
    base = os.path.dirname(os.path.abspath(__file__))
    def val(key, default): return env.get(key, default)
    state = val('MANA_VIVAHA_STATE_DIR', base)
    media = os.path.realpath(val('MANA_VIVAHA_MEDIA_DIR', '/tmp'))
    token = env.get('TSAP_TOKEN_VERSIONS_FILE', '').strip() or os.path.join(base, 'token_versions.json')
    entries = [('state directory', state, True),
               ('core profiles/payments database', env.get('TSAP_DB_FILE') or os.path.join(base, 'data_db.json'), False),
               ('token-revocation versions', os.path.abspath(token), False)]
    for label, key, default, directory in PATH_SPECS:
        entries.append((label, val(key, os.path.join(base, default)), directory))
    entries.extend([
        ('creator campaigns', val('MANA_VIVAHA_REFERRAL_FILE', os.path.join(base, 'referral_state.json')) + '.campaigns.json', False),
        ('consent ledger', os.path.join(state, 'consent_ledger_state.json'), False),
        # The erasure ledger is a durable store like the rest: an id whose person was
        # erased must survive a restore, so it belongs in the same inventory the boot
        # gate and the restore path both read. main.py already declared it; this is the
        # same entry on the side that enumerates the paths.
        ('erasure ledger', os.path.abspath(os.path.join(
            os.path.abspath(env.get('MANA_VIVAHA_ERASURE_LEDGER_DIR', '').strip())
            if env.get('MANA_VIVAHA_ERASURE_LEDGER_DIR', '').strip()
            else os.path.join(
                os.path.abspath(
                    env.get('MANA_VIVAHA_STATE_DIR', '').strip()
                    or env.get('MANA_VIVAHA_APP_STATE_DIR', '').strip()
                    or os.path.join(os.path.expanduser('~'), '.local', 'share', 'manavivaha', 'state')
                ),
                'erasure',
            ),
            'ledger.jsonl',
        )), False),
        # The ledger and the audit log are the same store's two files and both are
        # enumerated here for the same reason: main.py declares them so a boot that
        # resolves either inside the code directory is refused, and a store that appears
        # in one manifest and not the other is a store that refusal cannot see. Each
        # expression mirrors its module function exactly - erasure_ledger.ledger_dir()'s
        # three variables for the directory, and the audit log's own variable first -
        # because an entry that is right only when the operator has set nothing is the
        # kind of divergence that gets copied forward by whoever reads it next.
        ('erasure audit log', os.path.abspath(
            env.get('MANA_VIVAHA_ERASURE_LOG_FILE', '').strip()
            or os.path.join(
                os.path.abspath(env.get('MANA_VIVAHA_ERASURE_LEDGER_DIR', '').strip())
                if env.get('MANA_VIVAHA_ERASURE_LEDGER_DIR', '').strip()
                else os.path.join(
                    os.path.abspath(
                        env.get('MANA_VIVAHA_STATE_DIR', '').strip()
                        or env.get('MANA_VIVAHA_APP_STATE_DIR', '').strip()
                        or os.path.join(os.path.expanduser('~'), '.local', 'share', 'manavivaha', 'state')
                    ),
                    'erasure',
                ),
                'audit.jsonl',
            )
        ), False),
        # The escalation log sits in the same directory as the audit log and is enumerated
        # for the same reason: main.py declares it so a boot that resolves it inside the code
        # directory is refused, and a store that appears in one manifest and not the other is
        # a store that refusal cannot see. The expression mirrors
        # erasure.escalations_path() exactly - the audit log's own variable first, then the
        # ledger directory's three, then the filename.
        ('erasure escalations', os.path.abspath(
            os.path.join(
                os.path.dirname(
                    env.get('MANA_VIVAHA_ERASURE_LOG_FILE', '').strip()
                    or os.path.join(
                        os.path.abspath(env.get('MANA_VIVAHA_ERASURE_LEDGER_DIR', '').strip())
                        if env.get('MANA_VIVAHA_ERASURE_LEDGER_DIR', '').strip()
                        else os.path.join(
                            os.path.abspath(
                                env.get('MANA_VIVAHA_STATE_DIR', '').strip()
                                or env.get('MANA_VIVAHA_APP_STATE_DIR', '').strip()
                                or os.path.join(os.path.expanduser('~'), '.local', 'share', 'manavivaha', 'state')
                            ),
                            'erasure',
                        ),
                        'audit.jsonl',
                    )
                )
                or '.',
                'escalations.jsonl',
            )
        ), False),
        ('saved searches', os.path.join(state, 'saved_searches_state.json'), False),
        ('ecosystem 3.0 state', os.path.abspath(env.get('MANA_VIVAHA_ECOSYSTEM_FILE', '').strip() or os.path.join(state if env.get('MANA_VIVAHA_STATE_DIR', '').strip() else base, 'ecosystem3_state.json')), False),
        ('phase 2 state', os.path.abspath(env.get('MANA_VIVAHA_PHASE2_FILE', '').strip() or os.path.join(state if env.get('MANA_VIVAHA_STATE_DIR', '').strip() else base, 'phase2_state.json')), False),
        ('phase 2 identity db', os.path.abspath(env.get('MANA_VIVAHA_IDENTITY_DB', '').strip() or os.path.join(state if env.get('MANA_VIVAHA_STATE_DIR', '').strip() else base, 'identity_phase2.sqlite3')), False),
        ('enterprise state', os.path.abspath(env.get('MANA_VIVAHA_ENTERPRISE_FILE', '').strip() or os.path.join(state if env.get('MANA_VIVAHA_STATE_DIR', '').strip() else base, 'enterprise_state.json')), False),
        ('stories', os.path.join(val('MANA_VIVAHA_APP_STATE_DIR', base), 'stories_state.json'), False),
        ('push subscriptions', os.path.join(val('MANA_VIVAHA_APP_STATE_DIR', base), 'push_state.json'), False),
        ('control audit', env.get('CONTROL_AUDIT_FILE', '').strip(), False),
        ('media root', media, True),
        *[(label, os.path.join(media, sub), True) for label, sub in (
            ('profile cards','cards'), ('profile photos','photos'), ('voice introductions','voice'), ('jathakam uploads','jathakam'))],
        ('vendor poster output', env.get('VENDOR_POSTER_DIR', '').strip(), True),
        ('referral poster output', env.get('REFERRAL_POSTER_DIR', '').strip(), True),
    ])
    return entries

PATH_SPECS = [
 ('payment/offer state','MANA_VIVAHA_PAYPRO_FILE','paypro14.json',False),
 ('ad campaigns','MANA_VIVAHA_ADS_FILE','ads13.json',False),
 ('astrology records','MANA_VIVAHA_ASTRO_FILE','astro13.json',False),
 ('CMS content','MANA_VIVAHA_CMS_FILE','cms15.json',False),
 ('channel overrides','MANA_VIVAHA_CHANMAP_FILE','chanmap15.json',False),
 ('money audit','MANA_VIVAHA_MONEY_AUDIT_FILE','money_audit26.jsonl',False),
 ('member audit trail','MANA_VIVAHA_MEMBER_AUDIT_FILE','member_audit.jsonl',False),
 ('publisher log','MANA_VIVAHA_PUBLISH_LOG_FILE','publish_log.jsonl',False),
 ('referrals','MANA_VIVAHA_REFERRAL_FILE','referral_state.json',False),
 ('referral partners','MANA_VIVAHA_REF_PARTNERS_FILE','refpartners19.json',False),
 ('referral partner export','MANA_VIVAHA_REF_PARTNERS_CSV','referral_partners.csv',False),
 ('retention log','MANA_VIVAHA_RETENTION_LOG_FILE','retention_log.json',False),
 ('retention archives','MANA_VIVAHA_RETENTION_BACKUP_DIR','backups',True),
 ('smart reveal state','MANA_VIVAHA_SMART12_FILE','unlocks12.json',False),
 ('spotlight state','MANA_VIVAHA_SPOTLIGHT_FILE','spotlight_promotions.json',False),
 ('vendor state','MANA_VIVAHA_VENDOR_STATE_FILE','vendor_state.json',False),
 ('WhatsApp anti-abuse state','MANA_VIVAHA_WA_STATE_FILE','wa_state.json',False),
 ('WhatsApp instance state','WA_INSTANCE_STATE','wa_pool_state.json',False),
 ('daily matches','MANA_VIVAHA_DAILY_MATCHES_FILE','daily_matches.json',False),
 ('weekly showcase','MANA_VIVAHA_WEEKLY_SHOWCASE_FILE','weekly_showcase.json',False),
 ('backup snapshots','MANA_VIVAHA_BACKUP_DIR','backups',True),
]


# Origins that only mean "a page served on this machine". A production box must
# not accept credentialed requests from them: allow_credentials is true on this
# app's CORS middleware, so a localhost origin is a member's own page talking to
# the site with that member's cookies.
LOCAL_ORIGIN_MARKERS = ("localhost", "127.0.0.1", "[::1]", "0.0.0.0")


def is_local_origin(origin: str) -> bool:
    value = str(origin or "").strip().lower()
    return any(marker in value for marker in LOCAL_ORIGIN_MARKERS)


def validate_public_surface(env, cors_origins, *, passkey_rp_id="", passkey_origins=(),
                            environment=None) -> list:
    """Check the public surface a production box presents, and say what to fix.

    A default that fails OPEN is a hole and refuses to boot: credentialed CORS
    from a localhost origin is exactly that. A default that fails CLOSED is a
    degraded feature and gets a warning: a passkey RP ID of localhost means
    members cannot use passkeys here, which opens nothing.

    Returns warnings. Raises for the hole.
    """
    environment = environment or classify_environment(env)
    if environment != "production":
        return []
    local = [o for o in (cors_origins or []) if is_local_origin(o)]
    if local:
        raise RuntimeError(
            "CORS_ORIGINS allows local origins in production (%s). This app sets "
            "allow_credentials=True, so a page served from the member's own machine "
            "could make authenticated requests to the live site. Set CORS_ORIGINS to "
            "the live site origins only." % ", ".join(sorted(local)))
    warnings = []
    if is_local_origin(passkey_rp_id) or any(is_local_origin(o) for o in (passkey_origins or ())):
        warnings.append(
            "passkeys are bound to localhost (PASSKEY_RP_ID=%r), so members cannot "
            "use passkeys on this box. Set PASSKEY_RP_ID and PASSKEY_ALLOWED_ORIGINS "
            "to the live site. This is a degraded feature, not an open door, so it "
            "does not stop the boot." % passkey_rp_id)
    return warnings


# The photo face-check sandbox bypass (sandbox_gates.face_bypass_allowed) needs
# both of these variables. A production process carrying the pair refuses to boot:
# the pair is the only thing that actually switches the face check off, so it is
# the thing worth failing on. One variable alone enables nothing, and failing a
# boot over a stray leftover key would trade a harmless variable for an outage.
FACE_BYPASS_SANDBOX_KEY = 'MANA_VIVAHA_SANDBOX'
FACE_BYPASS_REQUEST_KEY = 'MANA_VIVAHA_SANDBOX_FACE_BYPASS'


def sandbox_bypass_refusal(env, environment=None) -> str:
    """Why a production process may not carry the face-check bypass, or "".

    Non-production boxes return "": local test runs need the bypass, and they are
    the only place it is legitimate.
    """
    if (environment or classify_environment(env)) != 'production':
        return ''
    if (str(env.get(FACE_BYPASS_SANDBOX_KEY, '')).strip() != '1'
            or str(env.get(FACE_BYPASS_REQUEST_KEY, '')).strip() != '1'):
        return ''
    return ('The photo face-check sandbox bypass is requested in production: %s=1 '
            'and %s=1 are both set, which would skip the face check on every photo '
            'upload. Unset both variables on this box: the bypass is for local test '
            'runs only.' % (FACE_BYPASS_SANDBOX_KEY, FACE_BYPASS_REQUEST_KEY))


def validate_operator_config(env, auth_enabled, control_accounts, *, environment=None):
    from request_credit_policy import validate_request_credit_policy
    validate_request_credit_policy(env)
    # One classification, made once at startup and passed in, rather than each
    # check reading APP_ENV for itself.
    environment = environment or classify_environment(env)
    if environment != 'production':
        raise RuntimeError('APP_ENV must explicitly select production')
    _bypass_refusal = sandbox_bypass_refusal(env, environment)
    if _bypass_refusal:
        raise RuntimeError(_bypass_refusal)
    if not auth_enabled:
        raise RuntimeError('Authentication bypass flags are forbidden in production')
    if str(env.get('TSAP_RATE_LIMIT', '')).strip().lower() in {'0','false','no','off'}:
        raise RuntimeError('Rate limiting cannot be disabled in production')
    if str(env.get('MANA_TEST_PAYMENT_FIXTURES', '')).strip().lower() in {'1','true','yes','on'}:
        raise RuntimeError('Test payment fixtures are forbidden in production')
    for key in ('TSAP_AUTH_SECRET','ADMIN_KEY'):
        if len(str(env.get(key, '')).strip()) < 32:
            raise RuntimeError(key + ' (32+ random chars) is required in production')
    if not control_accounts:
        raise RuntimeError('No CONTROL owner/worker account configured in production')
    from auth_policy import validate_production_email
    validate_production_email(env)
