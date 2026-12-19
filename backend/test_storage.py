"""Temporary persistence paths for backend integration-test scripts.

Call ``isolate_test_stores("suite-name")`` before importing application modules.
Every write goes to a disposable directory outside the repository so a test can
never clear or replace a live/tracked store by accident.
"""
from __future__ import annotations

import atexit
import os
import shutil
import tempfile
from pathlib import Path


def isolate_test_stores(suite: str = "backend-test") -> str:
    root = tempfile.mkdtemp(prefix=f"mana-vivaha-{suite}-")
    atexit.register(shutil.rmtree, root, ignore_errors=True)
    base = Path(root)

    files = {
        "TSAP_DB_FILE": "data_db.json",
        "TSAP_TOKEN_VERSIONS_FILE": "quality-state/token_versions.json",
        "MANA_VIVAHA_PAYPRO_FILE": "paypro14.json",
        "MANA_VIVAHA_ADS_FILE": "ads13.json",
        "MANA_VIVAHA_CMS_FILE": "cms15.json",
        "MANA_VIVAHA_CHANMAP_FILE": "chanmap15.json",
        "MANA_VIVAHA_REFERRAL_FILE": "referral_state.json",
        "MANA_VIVAHA_REFERRAL_LEDGER_FILE": "referral_ledger.sqlite3",
        "MANA_VIVAHA_SMART12_FILE": "unlocks12.json",
        "MANA_VIVAHA_VENDOR_STATE_FILE": "vendor_state.json",
        "MANA_VIVAHA_ASTRO_FILE": "astro13.json",
        "MANA_VIVAHA_WA_STATE_FILE": "wa_state.json",
        "WA_INSTANCE_STATE": "wa_pool_state.json",
        "MANA_VIVAHA_REF_PARTNERS_FILE": "refpartners19.json",
        "MANA_VIVAHA_REF_PARTNERS_CSV": "referral_partners.csv",
        "MANA_VIVAHA_SPOTLIGHT_FILE": "spotlight_promotions.json",
        "MANA_VIVAHA_DAILY_MATCHES_FILE": "daily_matches.json",
        "MANA_VIVAHA_WEEKLY_SHOWCASE_FILE": "weekly_showcase.json",
        "MANA_VIVAHA_RETENTION_LOG_FILE": "retention_log.json",
        "MANA_VIVAHA_MONEY_AUDIT_FILE": "money_audit26.jsonl",
        "MANA_VIVAHA_PUBLISH_LOG_FILE": "publish_log.jsonl",
        "MANA_VIVAHA_BACKUP_DIR": "backups",
        "MANA_VIVAHA_CHANNEL_SETUP_STATE_FILE": "channel_setup_state.json",
        "MANA_VIVAHA_ECOSYSTEM_FILE": "quality-state/ecosystem3_state.json",
        "MANA_VIVAHA_PHASE2_FILE": "quality-state/phase2_state.json",
        "MANA_VIVAHA_IDENTITY_DB": "quality-state/identity_phase2.sqlite3",
        "MANA_VIVAHA_ENTERPRISE_FILE": "quality-state/enterprise_state.json",
        "MANA_VIVAHA_CHANNEL_REPORT_DIR": "channel-reports",
        "PREVIEW_DIR": "previews",
    }
    for name, filename in files.items():
        path = base / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        os.environ[name] = str(path)

    os.environ["CONTROL_AUDIT_FILE"] = str(base / "control-audit.jsonl")
    os.environ["MANA_VIVAHA_STATE_DIR"] = str(base / "quality-state")
    os.environ["MANA_VIVAHA_APP_STATE_DIR"] = str(base / "app-state")
    os.environ["MANA_VIVAHA_RETENTION_BACKUP_DIR"] = str(base / "retention-backups")
    os.environ["MANA_VIVAHA_TEST_DATA_DIR"] = root
    os.environ["MANA_VIVAHA_MEDIA_DIR"] = str(base / "media")
    # Development payment fixtures need an explicit, isolated-test-only opt-in.
    # Production startup rejects this flag even if a copied test environment leaks it.
    os.environ["MANA_TEST_PAYMENT_FIXTURES"] = "true"
    _repoint_import_time_paths()
    return root


# Some application modules resolve a store path from the environment ONCE, when
# they are imported (the referral ledger is the one that bit us). A suite that
# calls isolate_test_stores after such a module is already in sys.modules would
# otherwise keep writing to the first suite's file, and two test modules in one
# pytest process then share a ledger. That is invisible when each file runs in
# its own process, which is why the gate never saw it.
_IMPORT_TIME_PATHS = {
    "referral_ledger": (("LEDGER_FILE", "MANA_VIVAHA_REFERRAL_LEDGER_FILE"),),
    "db_store": (("DB_FILE", "TSAP_DB_FILE"),),
    "preview": (("PREVIEW_DIR", "PREVIEW_DIR"),),
    "referral_kit": (("POSTER_DIR", "REFERRAL_POSTER_DIR"),),
    "vendor_kit": (("POSTER_DIR", "VENDOR_POSTER_DIR"),),
    "wa_pool": (("STATE_FILE", "WA_INSTANCE_STATE"),),
}


def _repoint_import_time_paths() -> None:
    """Point already-imported modules at the store this suite just isolated."""
    import sys
    for module_name, attrs in _IMPORT_TIME_PATHS.items():
        module = sys.modules.get(module_name)
        if module is None:
            continue
        for attr, env_name in attrs:
            value = os.environ.get(env_name)
            if value:
                setattr(module, attr, value)
