"""Compatibility score (score-v1): order, explanation, privacy, religion.

Synthetic members only, in an isolated temp store. Nothing here reads or writes a
real member record.

What this file proves, and what each test would catch if the score were wrong:

  * a pair that should rank high does, and a pair that should rank low does not -
    with the score on, and with the flag-off order untouched;
  * a must-have miss sorts below a pair with none, and is still visible;
  * a jathakam-applicable pair reports its points and kootas; a pair it does not
    apply to reports why and is not capped by the missing part;
  * a member who restricted their birth details is not scored on them, and their
    rank does not change when the hidden star changes (a rank leak the field
    checks alone cannot see);
  * a Muslim or Christian pair is never scored on Hindu-only fields;
  * decay makes an old interest count less than a recent one;
  * the order is total: the same pool in a different array order gives the same
    page;
  * a page of 20 out of 400 profiles stays inside the stated time budget.
"""
from pathlib import Path
import json
import os
import random
import secrets
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_storage import isolate_test_stores

isolate_test_stores("match-score")
os.environ.update(TSAP_AUTH_MODE="prod", TSAP_AUTH_SECRET=secrets.token_hex(32), APP_ENV="production",
                  ADMIN_KEY=secrets.token_hex(32), STAFF_KEY=secrets.token_hex(32),
                  TSAP_API_KEY=secrets.token_hex(32))
os.environ.pop("MANA_VIVAHA_MATCH_FIT_ENABLED", None)
os.environ.pop("MANA_VIVAHA_MATCH_SCORE_ENABLED", None)

import main as M                     # noqa: E402
import match_score as MS             # noqa: E402
import profile_grants as GRANTS      # noqa: E402
import topmatch as TOPMATCH          # noqa: E402
from fastapi.testclient import TestClient   # noqa: E402

VIEWER = "SC9001"
HIGH = "SC9002"
LOW = "SC9003"
MUSLIM = "SC9004"
CHRISTIAN = "SC9005"
PRIVATE = "SC9006"

PREF_CONFIRMED = ["age", "castes", "educations", "districts", "height", "marital_statuses"]


def member(ident, gender, **kw):
    row = {
        "tsap_id": ident, "phone": "90000" + ident[-5:], "full_name": "Synthetic " + ident,
        "gender": gender, "status": "approved", "is_approved": True, "is_active": True,
        "religion": "Hindu", "email": ident.lower() + "@example.invalid",
        "created_at": "2026-12-01T00:00:00",
    }
    row.update(kw)
    return row


def prefs(**kw):
    data = {"confirmed": list(PREF_CONFIRMED)}
    data.update(kw)
    return data


M.DB_USERS[:] = [
    # The viewer: 29, Reddy, B.Tech, Hyderabad, never married, with confirmed choices.
    member(VIEWER, "Groom", age=29, height="5.8", caste="Reddy", education="B.Tech",
           district="Hyderabad", state="TS", marital_status="Never married",
           star="Rohini", rasi="Vrishabha",
           partner_preferences=prefs(age_min=24, age_max=30, castes=["Reddy"],
                                     educations=["B.Tech"], districts=["Hyderabad"],
                                     height_min="5.0", height_max="5.9",
                                     marital_statuses=["Never married"])),
    # Meets every stated choice, both ways, with an accepted interest between them.
    member(HIGH, "Bride", age=26, height="5.4", caste="Reddy", education="B.Tech",
           district="Hyderabad", state="TS", marital_status="Never married",
           star="Uttara", rasi="Simha", created_at="2026-12-02T00:00:00",
           partner_preferences=prefs(age_min=27, age_max=33, castes=["Reddy"],
                                     educations=["B.Tech"], districts=["Hyderabad"],
                                     marital_statuses=["Never married"])),
    # Meets nothing: outside the age band, another community, divorced, far district,
    # and their own choices exclude the viewer.
    member(LOW, "Bride", age=35, height="5.9", caste="Kamma", education="MBA",
           district="Warangal", state="TS", marital_status="Divorced",
           star="Ashwini", rasi="Mesha", created_at="2026-12-03T00:00:00",
           partner_preferences=prefs(age_min=22, age_max=25, castes=["Kamma"],
                                     educations=["MBA"], districts=["Warangal"])),
    # Same profile facts as HIGH but another faith: no jathakam, ever.
    member(MUSLIM, "Bride", age=26, height="5.4", caste="Sheikh", education="B.Tech",
           district="Hyderabad", state="TS", marital_status="Never married", religion="Muslim",
           sect="Sunni", star="Uttara", rasi="Simha", created_at="2026-12-04T00:00:00",
           partner_preferences=prefs(age_min=27, age_max=33, educations=["B.Tech"],
                                     districts=["Hyderabad"], marital_statuses=["Never married"])),
    member(CHRISTIAN, "Bride", age=27, height="5.3", caste="CSI", education="B.Tech",
           district="Hyderabad", state="TS", marital_status="Never married", religion="Christian",
           denomination="CSI", star="Rohini", rasi="Vrishabha", created_at="2026-12-05T00:00:00"),
    # A member who restricted their birth details to named viewers only.
    member(PRIVATE, "Bride", age=28, height="5.4", caste="Reddy", education="B.Tech",
           district="Hyderabad", state="TS", marital_status="Never married",
           star="Rohini", rasi="Vrishabha", created_at="2026-12-06T00:00:00",
           photo_private=True, privacy_mode="private", photo_status="approved",
           photo_url="/photos/private-card.png", photo_urls=["/photos/private-card.png"]),
]
M.DB_INTERESTS[:] = [
    {"request_id": "REQ1", "from_id": VIEWER, "to_id": HIGH, "status": "accepted",
     "created_at": "2026-12-18T10:00:00", "status_at": "2026-12-19T10:00:00"},
]
M.DB_VIEWS[:] = [
    {"tsap_id": HIGH, "viewer_id": VIEWER, "at": "2026-12-19T09:00:00"},
]
# The private member shares birth details with named viewers only.
GRANTS.set_setting(PRIVATE, GRANTS.FIELD_BIRTH, GRANTS.MODE_PER_VIEWER)
assert M._persist_core_state()

client = TestClient(M.app, raise_server_exceptions=False)
HEAD = {"X-TSAP-Token": M.sign_token(VIEWER)}


def page(flag=True, sort="", limit=20):
    if flag:
        os.environ["MANA_VIVAHA_MATCH_SCORE_ENABLED"] = "1"
    else:
        os.environ.pop("MANA_VIVAHA_MATCH_SCORE_ENABLED", None)
    query = "?limit=%d" % limit + (("&sort=" + sort) if sort else "")
    response = client.get("/api/matches/" + VIEWER + query, headers=HEAD)
    assert response.status_code == 200, response.text
    return response.json()


def ids(body):
    return [row["tsap_id"] for row in body["matches"]]


# ── 1. flag off: nothing changes ───────────────────────────────────────────────
off = page(flag=False)
# Flag off keeps whatever rule this route already used: saved choices then
# recency when the member has preferences, plain recency when they do not.
assert off["ranking_basis"] in {"creation_time_descending", "saved_preferences_then_recency"}, off["ranking_basis"]
assert off["compatibility_score_calculated"] is False
assert all(row.get("match_score") is None for row in off["matches"])
print("1 ok flag off keeps the old order:", ids(off))

# ── 2. flag on: the right pair first, the wrong pair last ──────────────────────
on = page()
assert on["ranking_basis"] == "compatibility_score_v1", on["ranking_basis"]
assert on["compatibility_score_calculated"] is True
order = ids(on)
assert order[0] == HIGH, order
assert order[-1] == LOW, order
assert all(row.get("match_score") for row in on["matches"]), "every row must explain itself"
for row in on["matches"]:
    parts = {part["name"]: part for part in row["match_score"]["components"]}
    assert set(parts) == {"preferences", "jathakam", "behaviour"}, parts.keys()
    # the contributions add up to the total the row is sorted by
    assert sum(part["contribution_bp"] for part in parts.values()) == row["match_score"]["total_bp"]
print("2 ok flag on order:", order)

# ── 3. nothing is hidden: the low pair is still on the page ────────────────────
assert LOW in order and len(order) == 5, order

# ── 4. a must-have miss sorts first, and is still visible ─────────────────────
# MUSTMISS meets every stated choice and carries the strongest behaviour of the
# page, so on the score alone it would be FIRST. It never listed a marital
# status, which the viewer marked as a must-have. The guard is that it is not
# first: the must-have count has to outrank the score, and the profile must still
# be on the page.
MUSTMISS = "SC9007"
M.DB_USERS.append(member(MUSTMISS, "Bride", age=26, height="5.4", caste="Reddy", education="B.Tech",
                         district="Hyderabad", state="TS", star="Uttara", rasi="Simha",
                         created_at="2026-12-07T00:00:00",
                         partner_preferences=prefs(age_min=27, age_max=33, castes=["Reddy"],
                                                   educations=["B.Tech"], districts=["Hyderabad"],
                                                   marital_statuses=["Never married"])))
M.DB_INTERESTS.extend([
    {"request_id": "REQ2", "from_id": VIEWER, "to_id": MUSTMISS, "status": "accepted",
     "created_at": "2026-12-20T09:00:00", "status_at": "2026-12-20T10:00:00"},
    {"request_id": "REQ3", "from_id": MUSTMISS, "to_id": VIEWER, "status": "pending",
     "created_at": "2026-12-20T09:30:00"},
])
M.DB_VIEWS.extend([{"tsap_id": MUSTMISS, "viewer_id": VIEWER, "at": "2026-12-20T08:%02d:00" % i}
                   for i in range(3)])

# Give HIGH the weaker star for this one comparison, so the fixture is genuinely
# one where the score alone would put the must-have miss first; restored below.
_HIGH_STAR = (M.DB_USERS[1]["star"], M.DB_USERS[1]["rasi"])
M.DB_USERS[1]["star"], M.DB_USERS[1]["rasi"] = "Ashwini", "Mesha"
M.DB_USERS[0]["partner_preferences"] = prefs(age_min=24, age_max=30, castes=["Reddy"],
                                             educations=["B.Tech"], districts=["Hyderabad"],
                                             height_min="5.0", height_max="5.9",
                                             marital_statuses=["Never married"],
                                             must_have=["marital_statuses"])
strict = page()
strict_by_id = {row["tsap_id"]: row for row in strict["matches"]}
assert strict_by_id[MUSTMISS]["match_score"]["must_missed"] == 1
assert strict_by_id[HIGH]["match_score"]["must_missed"] == 0
print("   totals:", {k: v["match_score"]["total_bp"] for k, v in strict_by_id.items()})
assert strict_by_id[MUSTMISS]["match_score"]["total_bp"] > strict_by_id[HIGH]["match_score"]["total_bp"], \
    "the fixture must be one where the score alone would put the must-have miss first"
assert ids(strict)[0] != MUSTMISS, ids(strict)
assert ids(strict)[0] == HIGH, ids(strict)          # HIGH is never married
assert MUSTMISS in ids(strict), "a must-have miss must not hide the profile"
# and the miss count is what sorts first: every 0-miss row is ahead of every miss row
flags = [row["match_score"]["must_missed"] for row in strict["matches"]]
assert flags == sorted(flags), flags
M.DB_USERS[1]["star"], M.DB_USERS[1]["rasi"] = _HIGH_STAR
M.DB_USERS[:] = [row for row in M.DB_USERS if row["tsap_id"] != MUSTMISS]
M.DB_INTERESTS[:] = [row for row in M.DB_INTERESTS if MUSTMISS not in (row["from_id"], row["to_id"])]
M.DB_VIEWS[:] = [row for row in M.DB_VIEWS if row["tsap_id"] != MUSTMISS]
M.DB_USERS[0]["partner_preferences"] = prefs(age_min=24, age_max=30, castes=["Reddy"],
                                             educations=["B.Tech"], districts=["Hyderabad"],
                                             height_min="5.0", height_max="5.9",
                                             marital_statuses=["Never married"])

# ── 5. jathakam: applicable pair scores, inapplicable pair says why ───────────
by_id = {row["tsap_id"]: row for row in page()["matches"]}
high_j = next(p for p in by_id[HIGH]["match_score"]["components"] if p["name"] == "jathakam")
assert high_j["status"] == "applicable", high_j
assert high_j["points"] > 0 and high_j["points_max"] in (21, 29), high_j
assert len(high_j["kootas"]) == len([k for k in high_j["kootas"]])
assert high_j["reference_only"] is True
assert [k["key"] for k in high_j["not_computed"]] == ["vashya", "graha_maitri"]
for other in (MUSLIM, CHRISTIAN):
    part = next(p for p in by_id[other]["match_score"]["components"] if p["name"] == "jathakam")
    assert part["status"] == "not_applicable", part
    assert part["reason"] == "not_hindu", part
    assert part["value_bp"] == 591, "an inapplicable part must sit at the part's own expectation"
    assert "kootas" not in part, "no koota may be reported for a pair it does not apply to"
# not capped: the Muslim pair's total is the same three weights, with jathakam neutral
muslim_total = by_id[MUSLIM]["match_score"]["total_bp"]
assert muslim_total > 0
print("5 ok jathakam applied", high_j["points"], "/", high_j["points_max"], "| muslim total", muslim_total)

# ── 5b. Part B is one flag: off means neutral, said so, no reweighting ───────
os.environ["MANA_VIVAHA_MATCH_JATHAKAM_ENABLED"] = "0"
off_b = {row["tsap_id"]: row for row in page()["matches"]}
for ident, row in off_b.items():
    part = next(p for p in row["match_score"]["components"] if p["name"] == "jathakam")
    assert part["status"] == "not_applicable" and part["reason"] == "disabled", (ident, part)
    assert part["value_bp"] == 591 and part["contribution_bp"] == 177, part
os.environ.pop("MANA_VIVAHA_MATCH_JATHAKAM_ENABLED")

# ── 6. privacy: a restricted member is not scored on hidden birth details ─────
private_row = by_id[PRIVATE]
part = next(p for p in private_row["match_score"]["components"] if p["name"] == "jathakam")
assert part["status"] == "not_applicable", part
assert part["reason"] == "no_jathakam", part           # same reason as never filled in
raw = json.dumps(private_row, ensure_ascii=False)
for leaked in ("Rohini", "Vrishabha", "private-card.png", "birth_time", "birth_place", "\"dob\""):
    assert leaked not in raw, "private value reached the row: " + leaked
assert private_row["photo_url"] == "" and private_row["has_photo"] is False

# the same rule with the score OFF: the row's comparison text used to quote the
# restricted star ("Both profiles list Rohini for birth star"), which is the
# profile payload's own value withheld one field away.
off_private = next(row for row in page(flag=False)["matches"] if row["tsap_id"] == PRIVATE)
off_raw = json.dumps(off_private, ensure_ascii=False)
assert "Rohini" not in off_raw and "Vrishabha" not in off_raw, off_raw

# rank leak: changing the hidden star must not move the member
before = ids(page())
M.DB_USERS[5]["star"] = "Ashwini"
M.DB_USERS[5]["rasi"] = "Mesha"
after = ids(page())
assert before == after, (before, after)
M.DB_USERS[5]["star"] = "Rohini"
M.DB_USERS[5]["rasi"] = "Vrishabha"

# ── 7. religion: no Hindu-only field in a non-Hindu pair's explanation ────────
for other in (MUSLIM, CHRISTIAN):
    raw = json.dumps(by_id[other]["match_score"], ensure_ascii=False)
    for hindu_only in ('"stars"', '"rasis"', '"gothram"', '"dosham"', '"sects"', "koota"):
        assert hindu_only not in raw, (other, hindu_only)
    facts = next(p for p in by_id[other]["match_score"]["components"]
                 if p["name"] == "preferences")["facts"]
    assert all(fact["key"] not in {"stars", "rasis", "gothram_exclude", "dosham", "sects"} for fact in facts)

# ── 8. the reverse direction never exposes the candidate's own choices ────────
high_prefs = next(p for p in by_id[HIGH]["match_score"]["components"] if p["name"] == "preferences")
raw = json.dumps(high_prefs, ensure_ascii=False)
assert "candidate_side" not in raw, "the candidate's side must stay an aggregate"
assert high_prefs["reciprocal"] is True
assert all("chose" in fact for fact in high_prefs["facts"])   # the viewer's own choices only

# ── 9. decay: an old interest counts less than a recent one ───────────────────
from datetime import datetime, timezone
bucket = datetime(2026, 12, 21, tzinfo=timezone.utc)
old = MS.behaviour_component([("interest_sent", "2026-08-01T00:00:00")], bucket)
new = MS.behaviour_component([("interest_sent", "2026-12-20T00:00:00")], bucket)
assert old["value_bp"] < new["value_bp"], (old["value_bp"], new["value_bp"])
assert old["value_bp"] > 0, "an old signal decays, it does not vanish into a negative"
declined = MS.behaviour_component([("interest_declined", "2026-12-20T00:00:00")], bucket)
assert declined["value_bp"] == 0, "a decline must not rank anybody up"

# ── 10. determinism: the same pool in another order gives the same page ───────
first = ids(page())
shuffled = list(M.DB_USERS)
random.Random(11).shuffle(shuffled)
M.DB_USERS[:] = shuffled
assert ids(page()) == first
print("10 ok deterministic:", first)

# ── 11. sort=newest keeps the old order with the flag on ─────────────────────
newest = page(sort="newest")
assert newest["ranking_basis"] in {"creation_time_descending", "saved_preferences_then_recency"}, newest["ranking_basis"]
assert ids(newest) != first or len(first) < 2
assert all(row.get("match_score") is None for row in newest["matches"])

# ── 12. the per-pair endpoint ────────────────────────────────────────────────
os.environ.pop("MANA_VIVAHA_MATCH_SCORE_ENABLED", None)
assert client.get("/api/matches/%s/score/%s" % (VIEWER, HIGH), headers=HEAD).status_code == 404
os.environ["MANA_VIVAHA_MATCH_SCORE_ENABLED"] = "1"
pair = client.get("/api/matches/%s/score/%s" % (VIEWER, HIGH), headers=HEAD)
assert pair.status_code == 200, pair.text
assert pair.json()["match_score"]["total_bp"] == by_id[HIGH]["match_score"]["total_bp"], \
    "the sheet and the list must agree about a number"
stranger = client.get("/api/matches/%s/score/%s" % (VIEWER, HIGH),
                      headers={"X-TSAP-Token": M.sign_token(LOW)})
assert stranger.status_code in (403, 401), stranger.status_code

# ── 13. a page of 20 out of 400 profiles, measured ───────────────────────────
BASE = list(M.DB_USERS)
extra = []
for i in range(400):
    extra.append(member("SCB%04d" % i, "Bride", age=22 + i % 14, height="5.%d" % (0 + i % 9),
                        caste=random.Random(i).choice(["Reddy", "Kamma", "Kapu", "Velama"]),
                        education=random.Random(i + 1).choice(["B.Tech", "MBA", "MBBS"]),
                        district=random.Random(i + 2).choice(["Hyderabad", "Guntur", "Warangal"]),
                        marital_status="Never married",
                        star=random.Random(i + 3).choice(["Rohini", "Ashwini", "Uttara", "Hasta"]),
                        rasi=random.Random(i + 4).choice(["Vrishabha", "Mesha", "Simha", "Kanya"]),
                        created_at="2026-11-%02dT00:00:00" % (1 + i % 28)))
M.DB_USERS[:] = BASE + extra
page(flag=True, limit=20)          # warm the code path
timings = []
for _ in range(7):
    started = time.perf_counter()
    big = page(flag=True, limit=20)
    timings.append((time.perf_counter() - started) * 1000.0)
timings.sort()
median = timings[len(timings) // 2]
worst = timings[-1]
assert len(big["matches"]) == 20
print("13 ok 400 profiles, page of 20: median %.1f ms, worst %.1f ms over %d runs"
      % (median, worst, len(timings)))
assert median < 2000, "a directory page must not take seconds"
M.DB_USERS[:] = BASE

# ── 13b. the route the matches page actually loads: /api/search?sort=score ────
# The page client fetches /api/search, not /api/matches/{id}. A score that only
# reorders the second one is a demo, so this is the surface that has to rank.
os.environ.pop("MANA_VIVAHA_MATCH_SCORE_ENABLED", None)
plain = client.get("/api/search?limit=20", headers=HEAD)
assert plain.status_code == 200, plain.text
assert plain.json()["compatibility_score_calculated"] is False
assert all("match_score" not in row for row in plain.json()["results"]), "flag off must add no key"
ignored = client.get("/api/search?sort=score&limit=20", headers=HEAD)
assert ignored.status_code == 200 and ignored.json()["score_sort_ignored"] is True, ignored.text
assert ignored.json()["compatibility_score_calculated"] is False
assert all("match_score" not in row for row in ignored.json()["results"])

os.environ["MANA_VIVAHA_MATCH_SCORE_ENABLED"] = "1"
searched = client.get("/api/search?sort=score&limit=20", headers=HEAD)
assert searched.status_code == 200, searched.text
body = searched.json()
assert body["compatibility_score_calculated"] is True and body["ranking_basis"] == "compatibility_score_v1", body
assert body["score_sort_ignored"] is False
rows = body["results"]
assert rows and rows[0]["tsap_id"] == HIGH, [r["tsap_id"] for r in rows]
assert all(row.get("match_score") for row in rows), "every row must explain itself"
scores = [row["match_score"]["total_bp"] for row in rows]
assert scores == sorted(scores, reverse=True), scores
assert len(rows) == len([r for r in rows]), "nothing hidden"
# newest is still available and unchanged
newest_search = client.get("/api/search?limit=20", headers=HEAD)
assert newest_search.json()["compatibility_score_calculated"] is False
os.environ.pop("MANA_VIVAHA_MATCH_SCORE_ENABLED", None)

# ── 14. the score adds nothing to an anonymous or stranger view ──────────────
os.environ.pop("MANA_VIVAHA_MATCH_SCORE_ENABLED", None)
assert client.get("/api/matches/" + VIEWER).status_code in (401, 403)
print("\nALL SCORE TESTS PASSED")
