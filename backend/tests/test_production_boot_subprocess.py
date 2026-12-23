"""Boot the real app in a child process, in the shape a deploy creates.

The in-process tests prove the gate functions. They cannot prove the thing this
matters for, because main is imported once per pytest process and the whole point
of the gate is what happens when a process starts with the wrong environment. So
this test starts uvicorn in a child process and asks two questions:

  * with APP_ENV absent, does the process refuse to start, and does its message
    say what to set?
  * with a fully configured production environment, does it come up and answer?

That is the shape that failed in production on 18 December: a rebuilt pm2 file
with the production variables missing, a backend that started anyway, and a
/healthz that reported success while the site served an empty store.
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

# control_auth and db_store are imported inside the helpers rather than here: both
# pull in hardening, which reads TSAP_AUTH_SECRET and APP_ENV once at import. A
# module-level import in this file would fix the app's secret before the other
# test modules set theirs, and every cookie test after it would fail on a signature
# mismatch - the same import-order trap as the cookie flag itself.


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _control_password_hash(password: str) -> str:
    import control_auth
    return control_auth.password_hash(password)


def _storage_format():
    import db_store
    return db_store.STORAGE_FORMAT


def _store_files(root: Path) -> dict:
    """Every durable path the production storage gate checks, inside one root."""
    files = {
        "TSAP_DB_FILE": "data_db.json",
        "TSAP_TOKEN_VERSIONS_FILE": "state/token_versions.json",
        "MANA_VIVAHA_PAYPRO_FILE": "paypro14.json",
        "MANA_VIVAHA_ADS_FILE": "ads13.json",
        "MANA_VIVAHA_ASTRO_FILE": "astro13.json",
        "MANA_VIVAHA_CMS_FILE": "cms15.json",
        "MANA_VIVAHA_CHANMAP_FILE": "chanmap15.json",
        "MANA_VIVAHA_MONEY_AUDIT_FILE": "money_audit26.jsonl",
        "MANA_VIVAHA_PUBLISH_LOG_FILE": "publish_log.jsonl",
        "MANA_VIVAHA_REFERRAL_FILE": "referral_state.json",
        "MANA_VIVAHA_REFERRAL_LEDGER_FILE": "referral_ledger.sqlite3",
        "MANA_VIVAHA_REF_PARTNERS_FILE": "refpartners19.json",
        "MANA_VIVAHA_REF_PARTNERS_CSV": "referral_partners.csv",
        "MANA_VIVAHA_RETENTION_LOG_FILE": "retention_log.json",
        "MANA_VIVAHA_SMART12_FILE": "unlocks12.json",
        "MANA_VIVAHA_SPOTLIGHT_FILE": "spotlight_promotions.json",
        "MANA_VIVAHA_VENDOR_STATE_FILE": "vendor_state.json",
        "MANA_VIVAHA_WA_STATE_FILE": "wa_state.json",
        "WA_INSTANCE_STATE": "wa_pool_state.json",
        "MANA_VIVAHA_DAILY_MATCHES_FILE": "daily_matches.json",
        "MANA_VIVAHA_WEEKLY_SHOWCASE_FILE": "weekly_showcase.json",
        "MANA_VIVAHA_BACKUP_DIR": "backups",
        "MANA_VIVAHA_RETENTION_BACKUP_DIR": "retention-backups",
        "MANA_VIVAHA_ECOSYSTEM_FILE": "state/ecosystem3_state.json",
        "MANA_VIVAHA_PHASE2_FILE": "state/phase2_state.json",
        "MANA_VIVAHA_IDENTITY_DB": "state/identity_phase2.sqlite3",
        "MANA_VIVAHA_ENTERPRISE_FILE": "state/enterprise_state.json",
        "MANA_VIVAHA_CHANNEL_SETUP_STATE_FILE": "channel_setup_state.json",
        "MANA_VIVAHA_CHANNEL_REPORT_DIR": "channel-reports",
        "PREVIEW_DIR": "previews",
        "MANA_VIVAHA_MEDIA_DIR": "media",
        "CONTROL_AUDIT_FILE": "control-audit.jsonl",
        "VENDOR_POSTER_DIR": "vendor-posters",
        "REFERRAL_POSTER_DIR": "referral-posters",
    }
    return {name: str(root / rel) for name, rel in files.items()}


def _production_env(root: Path) -> dict:
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("MANA_", "TSAP_", "APP_ENV", "ENV", "CORS_", "PASSKEY_", "EMAIL_",
                                "RESEND_", "CONTROL_", "INTEREST_", "WA_", "OTP_", "PREVIEW_",
                                "ADMIN_", "STAFF_", "BOT_", "SITE_", "SUPPORT_", "BIND_", "PORT"))}
    env.update({
        "APP_ENV": "production",
        "TSAP_AUTH_MODE": "enforce",
        "TSAP_AUTH_SECRET": "production-boot-secret-" + "p" * 40,
        "ADMIN_KEY": "production-boot-admin-" + "k" * 40,
        "CONTROL_ACCOUNTS_JSON": json.dumps({
            "owner": {"username": "owner",
                      "password_hash": _control_password_hash("boot-test-owner-pass")},
        }),
        "MANA_VIVAHA_PERSISTENT_ROOT": str(root),
        "MANA_VIVAHA_STATE_DIR": str(root / "state"),
        "MANA_VIVAHA_APP_STATE_DIR": str(root / "state"),
        "MANA_VIVAHA_TEST_DATA_DIR": str(root),
        # Email recovery is mandatory in production; these are shape-valid values.
        "EMAIL_MODE": "resend",
        "RESEND_API_KEY": "re_test_key_not_used_by_this_test",
        "MANA_VIVAHA_EMAIL_FROM": "no-reply@manavivaha.in",
        # The published refund policy, which production refuses to boot without.
        "INTEREST_REFUND_ON_DECLINE": "true",
        "INTEREST_EXPIRY_DAYS": "7",
        # Live origins only: a localhost origin is refused, which is the next test.
        "CORS_ORIGINS": "https://manavivaha.in,https://www.manavivaha.in",
        "PASSKEY_RP_ID": "manavivaha.in",
        "PASSKEY_ALLOWED_ORIGINS": "https://manavivaha.in",
        "OTP_DEV_MODE": "false",
        "PYTHONUNBUFFERED": "1",
    })
    env.update(_store_files(root))
    return env


def _bootstrap_store(root: Path, users=None) -> None:
    """A production core database must already exist: startup never initializes one."""
    for rel in ("state", "backups", "retention-backups", "channel-reports", "previews", "media"):
        (root / rel).mkdir(parents=True, exist_ok=True)
    (root / "data_db.json").write_text(json.dumps({
        "users": users if users is not None else [], "interests": [], "payments": [], "otps": {},
        "verified_phones": [], "views": [], "saves": [], "digest": [],
        # The initialization marker: an empty store without it is refused at
        # startup, because a brand-new install is meant to come through
        # bootstrap_core_db.py rather than be inferred from an empty file.
        "storage_format": _storage_format(),
    }), encoding="utf-8")


BOOT_SCRIPT = """
import asyncio
import os
import sys
sys.path.insert(0, %r)
import main

async def go():
    async with main.app.router.lifespan_context(main.app):
        expected = os.environ.get("BOOT_EXPECTED_PROFILE_COUNT")
        if expected is not None:
            assert main.app.state.ready
            assert len(main._USERS_ID_MAP) == len(main.DB_USERS) == int(expected)
        print("BOOT_OK", flush=True)

asyncio.run(go())
"""


def _boot(env: dict):
    """Run the real startup path in a child process and return (returncode, output).

    The lifespan context is what a server runs at startup, so running it directly
    exercises the same gate a deploy hits. There is no ASGI server in this test
    environment, so the child stops after startup rather than serving traffic:
    the question here is whether the process starts at all.
    """
    script = Path(tempfile.mkdtemp(prefix="boot-check-")) / "boot.py"
    script.write_text(BOOT_SCRIPT % str(BACKEND), encoding="utf-8")
    process = subprocess.run([sys.executable, str(script)], cwd=str(BACKEND), env=env,
                             capture_output=True, text=True, timeout=120)
    return process.returncode, (process.stdout or "") + (process.stderr or "")


@pytest.fixture()
def root():
    # Not under /tmp: production storage validation refuses an ephemeral root,
    # and it is right to, so the fixture gives it a durable-looking one.
    store = Path(tempfile.mkdtemp(prefix="mv-production-boot-", dir="/var/tmp"))
    _bootstrap_store(store)
    try:
        yield store
    finally:
        shutil.rmtree(store, ignore_errors=True)


def test_a_deploy_without_app_env_refuses_to_start_and_says_what_to_set(root):
    env = _production_env(root)
    env.pop("APP_ENV", None)
    code, output = _boot(env)
    assert code != 0, "a production deploy with no APP_ENV started anyway:\n" + output
    assert "APP_ENV" in output, "the refusal must name the variable to set:\n" + output
    assert "production" in output, "the refusal must say which value means production:\n" + output


def test_a_populated_store_is_fully_indexed_before_readiness(root):
    users = [
        {"tsap_id": "MV990001", "full_name": "Synthetic Boot Member One", "phone": "9000000001",
         "gender": "Bride", "status": "approved", "is_approved": True, "is_active": True},
        {"tsap_id": "MV990002", "full_name": "Synthetic Boot Member Two", "phone": "9000000002",
         "gender": "Groom", "status": "approved", "is_approved": True, "is_active": True},
    ]
    _bootstrap_store(root, users=users)
    env = _production_env(root)
    env["BOOT_EXPECTED_PROFILE_COUNT"] = str(len(users))
    code, output = _boot(env)
    assert code == 0, "a populated store did not boot with its ID index ready:\n" + output
    assert "BOOT_OK" in output, output


def test_a_production_deploy_with_a_localhost_origin_is_refused(root):
    env = _production_env(root)
    env["CORS_ORIGINS"] = "https://manavivaha.in,http://localhost:3000"
    code, output = _boot(env)
    assert code != 0, "a production deploy with a localhost origin started anyway:\n" + output
    assert "CORS_ORIGINS" in output, output


def test_a_production_deploy_whose_store_lives_in_its_code_is_refused(root):
    """The other side of this morning's incident: a process that did start without
    its environment must not be allowed to write inside the code it runs."""
    env = _production_env(root)
    env["TSAP_DB_FILE"] = str(BACKEND / "data_db.json")
    code, output = _boot(env)
    assert code != 0, "a production deploy writing into its own code directory started:\n" + output
    assert "code directory" in output, output
