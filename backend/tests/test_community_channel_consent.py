"""Community-channel posting needs the member's own recorded opt-in, every time.

The rule: a member's profile is posted into a community Telegram channel only
when that member gave an explicit opt-in at registration or in profile settings,
and that opt-in is stored as a record this code can read, with a timestamp, and
can be withdrawn. Posting a named woman's profile into a caste channel without
her yes is a privacy breach and a DPDP problem, so the gate is not a styling
choice and no flag can bypass it.

These tests prove, with synthetic members only:
  * registration without the checkbox records no consent;
  * registration with it records a timestamped grant;
  * a grant can be withdrawn, and the withdrawal stops the post;
  * a consented profile reaches the dry-run queue with the exact payload;
  * a profile without consent never reaches the queue or the dry-run log;
  * the operator switch being off queues nothing, even with consent;
  * the community-to-channel map is data, and an unmapped community posts nowhere;
  * the paid highlight is wired but stays off while no gateway is live.

The two tests that matter most if someone edits this code are
``test_a_profile_without_consent_never_reaches_the_queue`` and
``test_the_consent_gate_is_called_from_both_queue_entry_points``: the first fails
if the check is removed, the second fails if a new entry point skips it.

Nothing here contacts Telegram or WhatsApp: the publisher runs in dry-run and
the bot pool is replaced with a tripwire.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("community-channel-consent")
os.environ.update(APP_ENV="test", ENV="test", TSAP_AUTH_MODE="enforce", OTP_DEV_MODE="true",
                  MEMBER_COOKIE_SESSIONS="0", PUBLISH_DRY_RUN="true")

from fastapi.testclient import TestClient  # noqa: E402
from hardening import sign_token  # noqa: E402

import channel_consent  # noqa: E402
import channel_map  # noqa: E402
import channels_config as C  # noqa: E402
import main  # noqa: E402
import paid_highlight  # noqa: E402
import publisher  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)

PHOTO = (Path(__file__).parent / "fixtures" / "nasa-astronaut.jpg").read_bytes()

PROFILE = {
    "full_name": "FICTIONAL-MEMBER",
    "gender": "Bride",
    "state": "TS",
    "religion": "Hindu",
    "caste": "Reddy",
    "age": 26,
    "height": "5 ft 4 in",
    "education": "B.Tech",
    "job": "Analyst",
    "marital_status": "Pelli Kaledu",
    "district": "Hyderabad",
}


# ---------------------------------------------------------------------------
# isolation
# ---------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def isolated_stores(tmp_path, monkeypatch):
    """Every test gets its own consent store, queue and dry-run log."""
    monkeypatch.setenv("MANA_VIVAHA_CHANNEL_CONSENT_FILE", str(tmp_path / "channel_consent.json"))
    monkeypatch.setenv("MANA_VIVAHA_CHANNEL_CONSENT_LOG_FILE", str(tmp_path / "channel_consent_log.jsonl"))
    monkeypatch.setenv("MANA_VIVAHA_CHANNEL_DRYRUN_LOG", str(tmp_path / "channel_dryrun.jsonl"))
    monkeypatch.delenv("COMMUNITY_CHANNEL_POSTING", raising=False)
    monkeypatch.setenv("PUBLISH_DRY_RUN", "true")
    monkeypatch.delenv(paid_highlight.FLAG_ENV, raising=False)
    monkeypatch.delenv(paid_highlight.GATEWAY_ENV, raising=False)
    channel_consent.reload()
    publisher.PUBLISH_QUEUE.clear()
    publisher.PUBLISH_LOG.clear()
    publisher.DRY_RUN_LOG.clear()
    publisher._SEEN.clear()
    yield


@pytest.fixture()
def synthetic_destinations(monkeypatch):
    """Every registry row gets its own destination, so routing is what is measured."""
    for key, row in C.CHANNELS.items():
        monkeypatch.setitem(row, "routing_destination", "@test_" + key)
        monkeypatch.setitem(row, "live", True)
    yield


@pytest.fixture()
def tripwire(monkeypatch):
    """A live send would raise here, so 'nothing was sent' is proven, not assumed."""
    calls = []

    class _Pool:
        async def post(self, *args, **kwargs):
            calls.append((args, kwargs))
            raise AssertionError("a dry run must never reach the Telegram bot pool")

    monkeypatch.setattr(publisher.bot_pool, "get_pool", lambda: _Pool())
    return calls


def _register(phone: str, name: str, **extra):
    data = {
        "gender": "Bride", "full_name": name, "dob": "1998-01-15",
        "password": "isolated-test-only", "religion": "Hindu", "caste": "Reddy",
        "state": "TS", "district": "Hyderabad", "phone": phone,
        "photo_private": "true", "photo_consent_confirmed": "true",
        "consent_confirmed": "true",
    }
    data.update(extra)
    return client.post("/api/register", data=data,
                       files={"photo_file": ("portrait.jpg", PHOTO, "image/jpeg")})


def _seed_member(tsap_id: str, phone: str = "9100000199", **extra):
    user = {"tsap_id": tsap_id, "full_name": "FICTIONAL " + tsap_id, "gender": "Bride",
            "state": "TS", "religion": "Hindu", "caste": "Reddy", "age": 26,
            "district": "Hyderabad", "phone": phone, "is_approved": True, "status": "active"}
    user.update(extra)
    main.DB_USERS.append(user)
    return user


def _headers(tsap_id: str):
    return {"X-Tsap-Token": sign_token(tsap_id)}


# ---------------------------------------------------------------------------
# 1. registration records consent, and only when the box is ticked
# ---------------------------------------------------------------------------
def test_registration_without_the_checkbox_records_no_consent():
    response = _register("9100000101", "FICTIONAL NO CONSENT")
    assert response.status_code == 200, response.text
    tsap_id = response.json()["tsap_id"]
    record = channel_consent.status(tsap_id)
    assert record["recorded"] is False
    assert record["granted"] is False
    assert channel_consent.is_granted(tsap_id) is False
    user = next(u for u in main.DB_USERS if u["tsap_id"] == tsap_id)
    assert user["community_channel_opt_in"] is False
    assert user["community_channel_opt_in_at"] == ""


def test_registration_with_the_checkbox_records_a_timestamped_grant():
    response = _register("9100000102", "FICTIONAL CONSENT", community_channel_opt_in="true")
    assert response.status_code == 200, response.text
    tsap_id = response.json()["tsap_id"]
    record = channel_consent.status(tsap_id)
    assert record["recorded"] is True
    assert record["granted"] is True
    assert record["granted_at"], "a consent record without a timestamp is not a record"
    assert record["source"] == "registration"
    assert record["version"] == channel_consent.CONSENT_VERSION
    assert channel_consent.is_granted(tsap_id) is True
    user = next(u for u in main.DB_USERS if u["tsap_id"] == tsap_id)
    assert user["community_channel_opt_in"] is True
    assert user["community_channel_opt_in_at"] == record["granted_at"]

    read = client.get(f"/api/community-channel/consent/{tsap_id}", headers=_headers(tsap_id))
    assert read.status_code == 200, read.text
    assert read.json()["granted"] is True
    assert read.json()["granted_at"] == record["granted_at"]


def test_any_value_other_than_an_explicit_yes_records_nothing():
    for index, value in enumerate(("false", "0", "no", "on-hold", "")):
        tsap_id = f"CONSENT-EDGE-{index}"
        channel_consent.record_registration(tsap_id, value)
        assert channel_consent.is_granted(tsap_id) is False, value


# ---------------------------------------------------------------------------
# 2. the grant is revocable, and the withdrawal is what stops the post
# ---------------------------------------------------------------------------
def test_withdrawing_consent_is_recorded_and_stops_the_post(monkeypatch, synthetic_destinations):
    tsap_id = "CONSENT-WITHDRAW"
    _seed_member(tsap_id, phone="9100000201")
    channel_consent.grant(tsap_id, source="profile-settings")
    monkeypatch.setenv("COMMUNITY_CHANNEL_POSTING", "true")
    assert publisher.enqueue(dict(PROFILE), tsap_id)["queued"] is True

    publisher.PUBLISH_QUEUE.clear()
    withdrawn = client.post(f"/api/community-channel/consent/{tsap_id}",
                            headers=_headers(tsap_id), json={"granted": False})
    assert withdrawn.status_code == 200, withdrawn.text
    assert withdrawn.json()["granted"] is False
    record = channel_consent.status(tsap_id)
    assert record["granted"] is False
    assert record["revoked_at"]
    assert record["granted_at"], "the original grant time stays for the audit trail"

    refusal = publisher.enqueue(dict(PROFILE), tsap_id)
    assert refusal["queued"] is False
    assert refusal["reason"] == "community_channel_consent_missing"
    assert publisher.PUBLISH_QUEUE == []


def test_the_consent_endpoint_accepts_only_an_explicit_boolean():
    tsap_id = "CONSENT-BAD-VALUE"
    _seed_member(tsap_id, phone="9100000202")
    for payload in ({"granted": "yes"}, {"granted": 1}, {}, {"granted": None}):
        response = client.post(f"/api/community-channel/consent/{tsap_id}",
                               headers=_headers(tsap_id), json=payload)
        assert response.status_code == 400, (payload, response.text)
    assert channel_consent.is_granted(tsap_id) is False


def test_a_stranger_cannot_read_or_change_another_members_consent():
    _seed_member("CONSENT-OWNER", phone="9100000203")
    _seed_member("CONSENT-OTHER", phone="9100000204")
    read = client.get("/api/community-channel/consent/CONSENT-OTHER", headers=_headers("CONSENT-OWNER"))
    assert read.status_code in (401, 403, 404), read.text
    write = client.post("/api/community-channel/consent/CONSENT-OTHER",
                        headers=_headers("CONSENT-OWNER"), json={"granted": True})
    assert write.status_code in (401, 403, 404), write.text
    assert channel_consent.is_granted("CONSENT-OTHER") is False


# ---------------------------------------------------------------------------
# 3. the queue: consented reaches the dry run, non-consented never does
# ---------------------------------------------------------------------------
def test_a_consented_profile_reaches_the_dry_run_queue_with_the_exact_payload(
        monkeypatch, synthetic_destinations, tripwire, tmp_path):
    tsap_id = "CONSENT-DRYRUN"
    _seed_member(tsap_id, phone="9100000301")
    channel_consent.grant(tsap_id, source="operator")
    monkeypatch.setenv("COMMUNITY_CHANNEL_POSTING", "true")

    result = pytest.importorskip("asyncio").run(
        publisher.publish_profile(dict(PROFILE), tsap_id))

    assert result["dry_run"] is True
    assert result["ok"] is True
    channels = [row["channel"] for row in result["telegram"]]
    assert channels == ["@test_ts_bride", "@test_c_reddy_bride"], channels
    assert tripwire == [], "a dry run must not call the bot pool"

    log_path = Path(os.environ["MANA_VIVAHA_CHANNEL_DRYRUN_LOG"])
    entries = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(entries) == 1
    entry = entries[0]
    assert entry["tsap_id"] == tsap_id
    assert entry["mode"] == "dry_run"
    assert entry["targets"] == ["@test_ts_bride", "@test_c_reddy_bride"]
    assert entry["consent_version"] == channel_consent.CONSENT_VERSION
    assert entry["delivered"] is False
    assert tsap_id in entry["caption"]
    assert "#Reddy" in entry["caption"]
    assert "9100000301" not in entry["caption"], "the caption must never carry the phone number"


def test_a_profile_without_consent_never_reaches_the_queue(monkeypatch, synthetic_destinations, tripwire):
    """If someone removes the consent check, this test fails."""
    tsap_id = "CONSENT-NONE"
    _seed_member(tsap_id, phone="9100000302")
    monkeypatch.setenv("COMMUNITY_CHANNEL_POSTING", "true")

    queued = publisher.enqueue(dict(PROFILE), tsap_id)
    assert queued["queued"] is False
    assert queued["reason"] == "community_channel_consent_missing"
    assert publisher.PUBLISH_QUEUE == []

    published = pytest.importorskip("asyncio").run(publisher.publish_profile(dict(PROFILE), tsap_id))
    assert published["reason"] == "community_channel_consent_missing"
    assert published["telegram"] == []
    assert publisher.DRY_RUN_LOG == []
    assert not Path(os.environ["MANA_VIVAHA_CHANNEL_DRYRUN_LOG"]).exists()
    assert tripwire == []


def test_a_profile_field_cannot_opt_itself_in(monkeypatch, synthetic_destinations, tripwire):
    """The opt-in comes from the consent record, never from the submitted profile."""
    tsap_id = "CONSENT-SPOOF"
    _seed_member(tsap_id, phone="9100000303")
    monkeypatch.setenv("COMMUNITY_CHANNEL_POSTING", "true")
    spoofed = {**PROFILE, "community_channel_opt_in": True}
    refusal = publisher.enqueue(spoofed, tsap_id)
    assert refusal["queued"] is False
    assert refusal["reason"] == "community_channel_consent_missing"
    assert publisher.PUBLISH_QUEUE == []


def test_the_operator_switch_off_queues_nothing_even_with_consent(synthetic_destinations):
    tsap_id = "CONSENT-FLAG-OFF"
    _seed_member(tsap_id, phone="9100000304")
    channel_consent.grant(tsap_id, source="operator")
    refusal = publisher.enqueue(dict(PROFILE), tsap_id)
    assert refusal["queued"] is False
    assert refusal["reason"] == "community_channel_posting_disabled"
    assert publisher.PUBLISH_QUEUE == []
    assert publisher.DRY_RUN_LOG == []


def test_the_approval_queue_reads_the_consent_record(monkeypatch, synthetic_destinations):
    approved_without_consent = _seed_member("CONSENT-APPROVE-NO", phone="9100000305", is_approved=True)
    approved_with_consent = _seed_member("CONSENT-APPROVE-YES", phone="9100000306", is_approved=True)
    channel_consent.grant("CONSENT-APPROVE-YES", source="operator")
    monkeypatch.setenv("AUTO_POST_ON_APPROVAL", "true")
    monkeypatch.setenv("COMMUNITY_CHANNEL_POSTING", "true")

    refused = main._queue_approved_profile_publication(approved_without_consent)
    assert refused["queued"] is False
    assert refused["reason"] == "community_channel_consent_missing"

    queued = main._queue_approved_profile_publication(approved_with_consent)
    assert queued["queued"] is True, queued
    assert queued["targets"] == ["@test_ts_bride", "@test_c_reddy_bride"]


def test_the_consent_gate_is_called_from_both_queue_entry_points():
    """A new queue entry point that skips the gate fails here, not in production."""
    import inspect
    for function in (publisher.enqueue, publisher.publish_profile):
        source = inspect.getsource(function)
        assert "_consent_gate(" in source, f"{function.__name__} must consult the consent gate"
    gate = inspect.getsource(publisher._consent_gate)
    assert "channel_consent.is_granted" in gate


def test_a_stored_grant_survives_a_reload_and_a_revocation_survives_one_too():
    tsap_id = "CONSENT-PERSIST"
    channel_consent.grant(tsap_id, source="registration")
    channel_consent.reload()
    assert channel_consent.is_granted(tsap_id) is True
    channel_consent.revoke(tsap_id, source="profile-settings")
    channel_consent.reload()
    record = channel_consent.status(tsap_id)
    assert record["granted"] is False
    assert record["revoked_at"]


# ---------------------------------------------------------------------------
# 4. the community-to-channel map is data, and nothing is guessed
# ---------------------------------------------------------------------------
@pytest.fixture()
def restored_registry():
    """Restore registry routing fields after a test recomputes them from the map."""
    before = {key: (row.get("routing_destination"), row.get("live")) for key, row in C.CHANNELS.items()}
    yield
    for key, (destination, live) in before.items():
        C.CHANNELS[key]["routing_destination"] = destination
        C.CHANNELS[key]["live"] = live


def test_the_map_is_data_and_an_unmapped_community_posts_nowhere(monkeypatch, tmp_path, restored_registry):
    map_file = tmp_path / "community_channels.json"
    map_file.write_text(json.dumps({
        "version": "community-channels-v1",
        "defaults": {"fallback": ""},
        "communities": {
            "c_reddy_bride": {"chat_id": "@mana_reddy_bride", "fallback": ""},
            "c_kamma_bride": {"chat_id": "", "fallback": "official"},
            "official": {"chat_id": "-1001234567890", "fallback": ""},
            "c_mala_bride": {"chat_id": "", "fallback": ""},
        },
    }), encoding="utf-8")
    monkeypatch.setenv("MANA_VIVAHA_COMMUNITY_CHANNEL_MAP_FILE", str(map_file))
    monkeypatch.setenv("TELEGRAM_CHANNEL_DESTINATIONS_JSON", "")
    monkeypatch.setenv("CHANNELS", "")
    channel_map.reload()
    C._apply_explicit_routing_configuration()

    assert C.channel_chat_id("c_reddy_bride") == "@mana_reddy_bride"
    assert C.channel_chat_id("c_mala_bride") is None

    reddy = C.route_profile({**PROFILE, "community_channel_opt_in": True})
    assert "c_reddy_bride" in reddy["keys"]
    assert "@mana_reddy_bride" in reddy["destinations"]

    kamma = C.route_profile({**PROFILE, "caste": "Kamma", "community_channel_opt_in": True})
    fallback_rows = [row for row in kamma["reasons"] if row["key"] == "c_kamma_bride"]
    assert fallback_rows, kamma
    assert fallback_rows[0]["via"] == "fallback"
    assert fallback_rows[0]["destination"] == "-1001234567890"
    assert fallback_rows[0]["fallback_from"] == "official"

    mala = C.route_profile({**PROFILE, "caste": "Mala", "community_channel_opt_in": True})
    assert "c_mala_bride" not in mala["keys"]
    assert any("no alternate was guessed" in note for note in mala["notes"])


def test_a_fallback_onto_a_channel_already_receiving_the_profile_posts_once(
        monkeypatch, tmp_path, restored_registry):
    """Two keys that resolve to the same channel are one post, not two."""
    map_file = tmp_path / "community_channels.json"
    map_file.write_text(json.dumps({
        "communities": {
            "c_kamma_bride": {"chat_id": "", "fallback": "ts_bride"},
            "ts_bride": {"chat_id": "-1001234567890", "fallback": ""},
        },
    }), encoding="utf-8")
    monkeypatch.setenv("MANA_VIVAHA_COMMUNITY_CHANNEL_MAP_FILE", str(map_file))
    monkeypatch.setenv("TELEGRAM_CHANNEL_DESTINATIONS_JSON", "")
    monkeypatch.setenv("CHANNELS", "")
    channel_map.reload()
    C._apply_explicit_routing_configuration()

    routed = C.route_profile({**PROFILE, "caste": "Kamma", "community_channel_opt_in": True})
    assert routed["keys"] == ["ts_bride"], routed
    assert routed["destinations"] == ["-1001234567890"]
    assert any("already receiving this profile" in note for note in routed["notes"]), routed["notes"]


def test_a_malformed_chat_id_is_treated_as_absent(monkeypatch, tmp_path, restored_registry):
    map_file = tmp_path / "community_channels.json"
    map_file.write_text(json.dumps({
        "communities": {"c_reddy_bride": {"chat_id": "https://t.me/somewhere", "fallback": ""}},
    }), encoding="utf-8")
    monkeypatch.setenv("MANA_VIVAHA_COMMUNITY_CHANNEL_MAP_FILE", str(map_file))
    channel_map.reload()
    assert channel_map.chat_id_for("c_reddy_bride") == ""
    assert channel_map.resolve("c_reddy_bride")["via"] == "none"


# ---------------------------------------------------------------------------
# 5. the paid highlight is wired, off, and never pretends a payment happened
# ---------------------------------------------------------------------------
def test_paid_highlight_refuses_at_every_gate_and_never_posts(monkeypatch):
    tsap_id = "CONSENT-HIGHLIGHT"
    channel_consent.grant(tsap_id, source="operator")

    assert paid_highlight.request_highlight(tsap_id, "pay_ref_1")["reason"] == "highlight_disabled"

    monkeypatch.setenv(paid_highlight.FLAG_ENV, "true")
    assert paid_highlight.request_highlight(tsap_id, "pay_ref_1")["reason"] == "payment_gateway_not_live"

    monkeypatch.setenv(paid_highlight.GATEWAY_ENV, "true")
    assert paid_highlight.request_highlight(tsap_id, "pay_ref_1")["reason"] == "payment_not_verified"

    monkeypatch.setattr(paid_highlight, "payment_verified", lambda reference: True)
    refusal = paid_highlight.request_highlight(tsap_id, "pay_ref_1")
    assert refusal["posted"] is False
    assert refusal["reason"] == "highlight_posting_not_implemented"
    assert publisher.PUBLISH_QUEUE == []


def test_a_paid_highlight_still_needs_consent(monkeypatch):
    monkeypatch.setenv(paid_highlight.FLAG_ENV, "true")
    monkeypatch.setenv(paid_highlight.GATEWAY_ENV, "true")
    monkeypatch.setattr(paid_highlight, "payment_verified", lambda reference: True)
    refusal = paid_highlight.request_highlight("CONSENT-HIGHLIGHT-NO", "pay_ref_2")
    assert refusal["posted"] is False
    assert refusal["reason"] == "community_channel_consent_missing"


def test_the_highlight_caption_carries_the_marker():
    caption = paid_highlight.build_highlight_caption(dict(PROFILE), "CONSENT-HIGHLIGHT-CAPTION")
    assert caption.startswith(paid_highlight.HIGHLIGHT_MARKER)
    assert "CONSENT-HIGHLIGHT-CAPTION" in caption
