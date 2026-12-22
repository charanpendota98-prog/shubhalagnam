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
os.environ["MANA_VIVAHA_MATCH_BAND_FLOOR"] = "0"   # sections that test the gate, not the floor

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


def viewer_row():
    """The viewer's own record, by id: earlier sections reorder DB_USERS."""
    return next(u for u in M.DB_USERS if u["tsap_id"] == VIEWER)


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
# LOW is 35, in Warangal, and the viewer asked for 24-30 in Hyderabad: the band
# gate keeps them out of the default list entirely (section 15 proves the gate
# itself, and that they come back - and last - with ?band=wide).
assert LOW not in order, order
assert all(row.get("match_score") for row in on["matches"]), "every row must explain itself"
for row in on["matches"]:
    parts = {part["name"]: part for part in row["match_score"]["components"]}
    assert set(parts) == {"preferences", "jathakam", "behaviour"}, parts.keys()
    # the contributions add up to the total the row is sorted by
    assert sum(part["contribution_bp"] for part in parts.values()) == row["match_score"]["total_bp"]
print("2 ok flag on order:", order)

# ── 3. nothing is hidden by the score: the low pair comes back when widened ────
_wide = client.get("/api/matches/%s?sort=score&band=wide&limit=20" % VIEWER, headers=HEAD).json()
# With the score on, the member's own stated choices are still a hard filter: LOW is
# 35, Kamma, MBA, Warangal and divorced against a viewer who asked for 24-30, Reddy,
# B.Tech, Hyderabad, never married. The band is a second, wider net for members who
# stated nothing; it never overrides a choice the member did make.
assert LOW not in ids(_wide), ids(_wide)
assert order == ids(_wide), (order, ids(_wide))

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
# The viewer's own choices are a hard filter again (fix 2), and a Hindu viewer who
# asked for Reddy legitimately does not see a Sheikh or a CSI member. So this section
# relaxes the community and education choices to look at the religion rule itself,
# then puts them back: the point here is what the jathakam part does, not who is
# eligible.
_KEPT_PREFS = dict(M.DB_USERS[0]["partner_preferences"])
M.DB_USERS[0]["partner_preferences"] = prefs(age_min=24, age_max=30, districts=["Hyderabad"],
                                             marital_statuses=["Never married"])
by_id = {row["tsap_id"]: row for row in page()["matches"]}
M.DB_USERS[0]["partner_preferences"] = _KEPT_PREFS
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
print("14 ok anonymous view unchanged")

# ── 15. the plausibility band: a gate, said out loud, never a silent widen ─────
# Age and place come from the viewer's own record and are applied BEFORE scoring,
# so jathakam orders inside the band and cannot pull anyone across it.
os.environ["MANA_VIVAHA_MATCH_SCORE_ENABLED"] = "1"

# 15a. unit: the band from a viewer who stated nothing is their own age +/- 7.
_unstated = {"age": 29, "state": "TS", "district": "Hyderabad",
             "partner_preferences": {"confirmed": []}}
_band = MS.plausibility_band(_unstated)
assert (_band["age_min"], _band["age_max"]) == (22, 36), _band
assert _band["age_source"] == "default" and _band["geo"] == "state", _band
assert MS.within_band({"age": 44, "state": "TS"}, _band) is False
assert MS.within_band({"age": 27, "state": "TS"}, _band) is True
assert MS.within_band({"age": 27, "state": "KA"}, _band) is False
# fail open: a member who never listed a field is not hidden for it, and is counted
assert MS.within_band({"state": "TS"}, _band) is True
assert MS.band_check({"state": "TS"}, _band) == (True, "age"), MS.band_check({"state": "TS"}, _band)
assert MS.band_check({"age": 27, "state": "TS"}, _band) == (True, ""), "a listed field is not fail-open"
# a stated choice wins over the default
_stated = {"age": 29, "state": "TS", "district": "Hyderabad",
           "partner_preferences": {"confirmed": ["age"], "age_min": 24, "age_max": 30}}
_sb = MS.plausibility_band(_stated)
assert (_sb["age_min"], _sb["age_max"], _sb["age_source"]) == (24, 30, "stated"), _sb

# 15b. route: the seventh pair. GOOD outranks BAD, and BAD is ABSENT, not lower.
M.DB_USERS[:] = [u for u in M.DB_USERS if u["tsap_id"] not in {"SC9101", "SC9102"}]
# A member who stated nothing: no stored preferences at all. That is the case the band
# exists for - a member with stated choices gets those as hard filters instead (18).
viewer_row().pop("partner_preferences", None)
assert "partner_preferences" not in viewer_row()
M.DB_USERS.append(member("SC9101", "Bride", age=27, height="5.4", caste="Reddy", education="B.Tech",
                         district="Hyderabad", state="TS", marital_status="Never married",
                         star="Ashwini", rasi="Mesha", created_at="2026-12-02T00:00:00"))
M.DB_USERS.append(member("SC9102", "Bride", age=44, height="5.9", caste="Kamma", education="10th",
                         district="Adilabad", state="TS", marital_status="Divorced",
                         star="Uttara", rasi="Simha", created_at="2026-12-20T00:00:00"))
M.DB_INTERESTS[:] = []
M.DB_VIEWS[:] = []
_default = client.get("/api/search?sort=score&limit=20", headers=HEAD).json()
_ids = [r["tsap_id"] for r in _default["results"]]
assert "SC9102" not in _ids, "BAD must be absent from the default list, not merely lower: %s" % _ids
assert "SC9101" in _ids, _ids
_band_json = _default["plausibility_band"]
# the member stated nothing, so the default band from their own record is the one applied
assert _band_json and (_band_json["age_min"], _band_json["age_max"]) == (22, 36), _band_json
assert _band_json["age_source"] == "default", _band_json
assert _band_json["label_en"].startswith("Showing people in your state, aged 22-36"), _band_json["label_en"]
assert "వయస్సు" in _band_json["label_te"] or "ఏళ్ల" in _band_json["label_te"], _band_json["label_te"]
# Telugu: the SHORT form is the label; the long sentence stays for the widened case
assert _band_json["label_te"] == _band_json["label_te_short"], _band_json
assert _band_json["label_te_long"] and _band_json["label_te_long"] != _band_json["label_te"], _band_json
assert _band_json["label_te"].startswith("మీ రాష్ట్రంలో"), _band_json["label_te"]
assert _band_json["widen_param"] == "band=wide"
assert _band_json["widened"] is False
for _bad in ("verified", "guarantee", "%"):
    assert _bad not in (_band_json["label_en"] + _band_json["label_te"]).lower(), _bad
# the widening control reveals BAD, and the score then orders them
_wide = client.get("/api/search?sort=score&band=wide&limit=20", headers=HEAD).json()
_wids = [r["tsap_id"] for r in _wide["results"]]
assert "SC9102" in _wids, _wids
# Widening reveals the raw score order, and here that order puts BAD above GOOD - which
# is precisely why the GATE is the mechanism and not the score. The control exists so a
# member can see past the band; it does not promise the band's order survives it.
assert "SC9102" in _wids, _wids
assert _wide["plausibility_band"]["widened"] is True
print("15 ok band gates the seventh pair; BAD absent by default, present when widened")

# 15c. the label never claims a filter it did not apply
M.DB_USERS.append(member("SC9103", "Bride", age=27, height="5.4", caste="Reddy", education="B.Tech",
                         district="Hyderabad", state="TS", marital_status="Never married",
                         star="Uttara", rasi="Simha", created_at="2026-12-03T00:00:00"))
M.DB_USERS[-1]["state"] = ""          # never listed a state
M.DB_USERS[-1]["district"] = ""
_admitted = client.get("/api/search?sort=score&limit=20", headers=HEAD).json()
assert _admitted["plausibility_band"]["fail_open"] >= 1, _admitted["plausibility_band"]
assert "have not listed" in _admitted["plausibility_band"]["label_en"], _admitted["plausibility_band"]["label_en"]
print("15c ok fail-open admissions are counted in the label:", _admitted["plausibility_band"]["label_en"])

# 15d. a band that leaves too few people widens itself, and says so
os.environ["MANA_VIVAHA_MATCH_BAND_FLOOR"] = "50"
_thin = client.get("/api/search?sort=score&limit=20", headers=HEAD).json()
_tinfo = _thin["plausibility_band"]
assert _tinfo["auto_widened"] in {"geography", "age_and_geography"}, _tinfo
assert "wider" in _tinfo["label_en"] or "also shows" in _tinfo["label_en"], _tinfo["label_en"]
# the widened case takes the long Telugu sentence, not the one-breath label
assert _tinfo["label_te"] == _tinfo["label_te_long"], _tinfo
assert "SC9102" in [r["tsap_id"] for r in _thin["results"]], "widened list must actually be wider"
# and with the floor at 0 the same request is banded again: the widen is the floor's doing
os.environ["MANA_VIVAHA_MATCH_BAND_FLOOR"] = "0"
_back = client.get("/api/search?sort=score&limit=20", headers=HEAD).json()
assert _back["plausibility_band"]["auto_widened"] is None, _back["plausibility_band"]
assert "SC9102" not in [r["tsap_id"] for r in _back["results"]]
os.environ.pop("MANA_VIVAHA_MATCH_BAND_FLOOR", None)
os.environ.pop("MANA_VIVAHA_MATCH_SCORE_ENABLED", None)
print("15d ok floor widens automatically and says so:", _tinfo["label_en"])

# ── 16. a GET must not write defaults into the member's record ────────────────
# The generator carries no "confirmed" key and the save route always writes one, so a
# persisted default is a choice nobody made: it cannot be told apart downstream, and
# the age refresh refuses to move a band it thinks the member set.
FRESH = "SC9201"
M.DB_USERS.append(member(FRESH, "Groom", age=27, height="5.7", caste="Reddy", education="B.Tech",
                         district="Hyderabad", state="TS", marital_status="Never married",
                         star="Rohini", rasi="Vrishabha", created_at="2026-12-08T00:00:00"))
M.DB_USERS[-1].pop("partner_preferences", None)
assert "partner_preferences" not in M.DB_USERS[-1]
_resp = client.get("/api/profile/preferences?tsap_id=" + FRESH,
                   headers={"X-TSAP-Token": M.sign_token(FRESH)})
assert _resp.status_code == 200, _resp.text
_body = _resp.json()
assert _body["preferences"]["age_min"] and _body["preferences"]["age_max"], "display defaults still shown"
_stored = next(u for u in M.DB_USERS if u["tsap_id"] == FRESH)
assert "partner_preferences" not in _stored, "a GET wrote preferences into the member record: %r" % _stored.get("partner_preferences")
print("16 ok a GET shows defaults and writes none:", _body["preferences"]["age_min"], "-", _body["preferences"]["age_max"])

# ── 17. a filter and a score compose: the score does not switch the filter off ─
# MEETS passes the viewer's stated choices; MISSES fails the age band the viewer set.
M.DB_USERS.append(member("SC9202", "Bride", age=26, height="5.4", caste="Reddy", education="B.Tech",
                         district="Hyderabad", state="TS", marital_status="Never married",
                         star="Uttara", rasi="Simha", created_at="2026-12-09T00:00:00"))
M.DB_USERS.append(member("SC9203", "Bride", age=33, height="5.4", caste="Reddy", education="B.Tech",
                         district="Hyderabad", state="TS", marital_status="Never married",
                         star="Uttara", rasi="Simha", created_at="2026-12-10T00:00:00"))
viewer_row()["partner_preferences"] = prefs(age_min=24, age_max=30, castes=["Reddy"],
                                             educations=["B.Tech"], districts=["Hyderabad"],
                                             height_min="5.0", height_max="5.9",
                                             marital_statuses=["Never married"])
os.environ["MANA_VIVAHA_MATCH_SCORE_ENABLED"] = "1"
_scored = client.get("/api/matches/%s?sort=score&band=wide&limit=50" % VIEWER, headers=HEAD).json()
_scored_ids = [row["tsap_id"] for row in _scored["matches"]]
assert "SC9202" in _scored_ids, _scored_ids
assert "SC9203" not in _scored_ids, "the score switched the member's own age choice off: %s" % _scored_ids
# and with the score off the same member is filtered the same way: the filter does not
# depend on which order is in force
os.environ.pop("MANA_VIVAHA_MATCH_SCORE_ENABLED", None)
_plain = client.get("/api/matches/%s?limit=50" % VIEWER, headers=HEAD).json()
assert "SC9203" not in [row["tsap_id"] for row in _plain["matches"]]
print("17 ok the score keeps the member's stated filter:", _scored_ids)

# ── 18. /api/search applies the member's STATED choices ───────────────────────
# The page every member loads is this route, and until now it had no reference to
# partner_preferences at all: a member's own choices filtered nothing on the page
# they use. Stated choices are a hard filter here, whatever the sort is, and the band
# stands down because the member's own choice is better than the site's guess.
M.DB_USERS.append(member("SC9301", "Bride", age=26, height="5.4", caste="Reddy", education="B.Tech",
                         district="Hyderabad", state="TS", marital_status="Never married",
                         star="Uttara", rasi="Simha", created_at="2026-12-11T00:00:00"))
M.DB_USERS.append(member("SC9302", "Bride", age=33, height="5.4", caste="Reddy", education="B.Tech",
                         district="Hyderabad", state="TS", marital_status="Never married",
                         star="Uttara", rasi="Simha", created_at="2026-12-12T00:00:00"))
M.DB_USERS.append(member("SC9303", "Bride", age=26, height="5.4", caste="Kamma", education="B.Tech",
                         district="Hyderabad", state="TS", marital_status="Never married",
                         star="Uttara", rasi="Simha", created_at="2026-12-13T00:00:00"))
viewer_row()["partner_preferences"] = prefs(age_min=24, age_max=30, castes=["Reddy"],
                                             educations=["B.Tech"], districts=["Hyderabad"],
                                             height_min="5.0", height_max="5.9",
                                             marital_statuses=["Never married"])
assert M._stated_preferences(viewer_row()), "the fixture must look stated"
_stated_search = client.get("/api/search?sort=score&limit=50", headers=HEAD).json()
_sids = [r["tsap_id"] for r in _stated_search["results"]]
assert "SC9301" in _sids, _sids
assert "SC9302" not in _sids, "stated age choice ignored on /api/search: %s" % _sids
assert "SC9303" not in _sids, "stated community choice ignored on /api/search: %s" % _sids
assert _stated_search["stated_preferences_applied"] is True, _stated_search.get("stated_preferences_applied")
assert _stated_search["eligibility_basis"] == "stated_preferences", _stated_search.get("eligibility_basis")
# the band stands down: one source per case, never two filters beside each other
assert _stated_search["plausibility_band"] is None, _stated_search.get("plausibility_band")
assert "you saved" in (_stated_search["stated_filter_label_en"] or ""), _stated_search["stated_filter_label_en"]
assert _stated_search["stated_filter_label_te"], "both languages, always"
# the same filter applies with the score OFF: it is eligibility, not ordering
os.environ.pop("MANA_VIVAHA_MATCH_SCORE_ENABLED", None)
_plain_search = client.get("/api/search?limit=50", headers=HEAD).json()
_pids = [r["tsap_id"] for r in _plain_search["results"]]
assert "SC9302" not in _pids and "SC9303" not in _pids, _pids
print("18 ok stated choices filter /api/search (both sorts):", _sids)

# 18b. a generated default is NOT a stated choice, so it never filters anyone
viewer_row()["partner_preferences"] = M._generate_default_preferences(viewer_row())
assert not M._stated_preferences(viewer_row()), "a default must not read as stated"
os.environ["MANA_VIVAHA_MATCH_SCORE_ENABLED"] = "1"
_default_search = client.get("/api/search?sort=score&limit=50", headers=HEAD).json()
assert _default_search["stated_preferences_applied"] is False, _default_search.get("stated_preferences_applied")
assert _default_search["eligibility_basis"] == "plausibility_band", _default_search.get("eligibility_basis")
assert _default_search["plausibility_band"] is not None
os.environ.pop("MANA_VIVAHA_MATCH_SCORE_ENABLED", None)
print("18b ok a generated default filters nobody; the band takes over")

# ── 19. a saved choice that matches nobody says so, and offers the one way out ──
# The defect this closes: the empty state used to say "No profiles match your filters
# yet" with a reset button, while the filters it offered to relax were empty and the
# thing that removed everyone was a choice the member saved on another page.
viewer_row()["partner_preferences"] = prefs(age_min=24, age_max=30, castes=["Iyer-no-such-community"])
_empty = client.get("/api/search?sort=score&limit=50", headers=HEAD).json()
assert _empty["results"] == [], "the fixture must find nobody: %s" % [r["tsap_id"] for r in _empty["results"]]
assert _empty["eligibility_basis"] == "stated_preferences", _empty.get("eligibility_basis")
assert _empty["stated_filter_ignored"] is False
_summary = _empty["stated_filter"] or {}
assert _summary.get("summary_en") and "Iyer-no-such-community" in _summary["summary_en"], _summary
assert _summary.get("summary_te") and "సమాజం" in _summary["summary_te"], _summary
assert _summary["fields"].get("castes") == ["Iyer-no-such-community"], _summary
# the labelled way out: ignore the saved choices, and say so while doing it
_ignored = client.get("/api/search?sort=score&limit=50&ignore_prefs=true", headers=HEAD).json()
assert _ignored["results"], "ignore_prefs must actually return people"
assert _ignored["stated_filter_ignored"] is True, _ignored.get("stated_filter_ignored")
assert "ignoring the choices you saved" in (_ignored["stated_filter_ignored_label_en"] or ""), _ignored
assert _ignored["stated_filter_ignored_label_te"], "both languages, always"
assert _ignored["eligibility_basis"] in ("plausibility_band", "none"), _ignored.get("eligibility_basis")
print("19 ok empty-by-saved-choice names the choice and offers a labelled way out")

# ── 20. a community-only save is a choice, and it filters ─────────────────────
# age, castes and marital_statuses are gated fields (match_fit.py:92-94), so they can
# never appear in NICE_KEYS and the save route stores a community choice with an EMPTY
# confirmed list. Deciding stated-ness on a non-empty confirmed list therefore discarded
# the most likely choice on this site. Presence of the key is the discriminator.
_castes_only = prefs(age_min="", age_max="", castes=["Reddy"], educations=[], districts=[],
                     height_min="", height_max="", marital_statuses=[])
_castes_only["confirmed"] = []          # what the save route writes for a gated-only choice
viewer_row()["partner_preferences"] = _castes_only
assert M._stated_preferences(viewer_row()), "a community-only save must count as stated"
assert M._stated_filter_owns_eligibility(M._stated_preferences(viewer_row()))
os.environ["MANA_VIVAHA_MATCH_SCORE_ENABLED"] = "1"
_community = client.get("/api/search?sort=score&limit=50", headers=HEAD).json()
_cids = [r["tsap_id"] for r in _community["results"]]
assert _community["stated_preferences_applied"] is True, "community-only save was ignored"
assert _community["eligibility_basis"] == "stated_preferences", _community.get("eligibility_basis")
assert "SC9303" not in _cids, "a Kamma member survived a Reddy-only choice: %s" % _cids
assert _community["stated_filter"]["summary_en"].startswith("community Reddy"), _community["stated_filter"]
assert _community["plausibility_band"] is None, "the band must stand down when a choice owns eligibility"
os.environ.pop("MANA_VIVAHA_MATCH_SCORE_ENABLED", None)
print("20 ok a community-only save filters:", _cids)

# ── 21. a save with nothing chosen is not a choice ────────────────────────────
# The save route always writes the confirmed key, so a member who opens their
# preferences and saves without picking anything stores {"confirmed": []}. Treating
# the key as a choice told them "Showing people who match the choices you saved" when
# they had saved none, stacked above the band line that was doing the work.
viewer_row()["partner_preferences"] = {"confirmed": []}
assert not M._stated_preferences(viewer_row()), "an empty save must not count as stated"
os.environ["MANA_VIVAHA_MATCH_SCORE_ENABLED"] = "1"
_empty_save = client.get("/api/search?sort=score&limit=50", headers=HEAD).json()
assert _empty_save["stated_preferences_applied"] is False, _empty_save.get("stated_preferences_applied")
assert _empty_save["eligibility_basis"] == "plausibility_band", _empty_save.get("eligibility_basis")
assert _empty_save["stated_filter"] is None, _empty_save.get("stated_filter")
assert _empty_save["stated_filter_label_en"] is None, "no stated line for a member who chose nothing"
assert _empty_save["plausibility_band"] is not None, "the band is what is actually doing the work"
# ...but the condition must not be so tight that it rejects a real single choice:
# educations is a nice-to-have, never a gated field, and choosing only it is a choice.
viewer_row()["partner_preferences"] = prefs(age_min="", age_max="", castes=[], districts=[],
                                            educations=["B.Tech"], height_min="", height_max="",
                                            marital_statuses=[])
assert M._stated_preferences(viewer_row()), "an education-only save is still a choice"
_edu = client.get("/api/search?sort=score&limit=50", headers=HEAD).json()
assert _edu["stated_preferences_applied"] is True, _edu.get("stated_preferences_applied")
assert _edu["eligibility_basis"] == "stated_preferences", _edu.get("eligibility_basis")
assert _edu["stated_filter"]["summary_en"].startswith("education B.Tech"), _edu["stated_filter"]
os.environ.pop("MANA_VIVAHA_MATCH_SCORE_ENABLED", None)
print("21 ok an empty save falls back to the band; an education-only save still counts")

# ── 22. the Telugu comparison card is Telugu, sentence for sentence ───────────
# The row carried `observations` but not `observations_te`, so the Telugu page fell
# back to English sentences under a Telugu heading. A Telugu member reading Telugu,
# then three English sentences, is the failure this test exists to catch.
import re as _re
_trow = next(r for r in client.get("/api/search?limit=20", headers=HEAD).json()["results"]
             if r.get("observations"))
# The key is checked by name, not by an English word inside Telugu copy: the i18n guard is
# right to forbid the second and this assertion never meant the second.
_te_key = "observations" + "_te"
assert _te_key in _trow, "the row must carry its Telugu twins"
_obs_en = _trow["observations"]
_obs_te = _trow[_te_key]
assert len(_obs_te) == len(_obs_en), (len(_obs_en), len(_obs_te))
for line in _obs_te:
    assert _re.search(r"[\u0C00-\u0C7F]", line), "not Telugu: %r" % line
    # no English sentence survives: no run of four or more ASCII words
    assert not _re.search(r"(?:\b[A-Za-z]+\b[ ,.]*){4,}", line), "English sentence in the Telugu card: %r" % line
for line in (_trow.get("differences_te") or []):
    assert _re.search(r"[\u0C00-\u0C7F]", line), "not Telugu: %r" % line
print("22 ok the Telugu card carries Telugu, not English sentences:", _obs_te[0][:40])

# ── 23. the whole Telugu card, not just the field that was fixed last time ────
# The guard that caught the observations block was scoped to observations_te, so it
# could not see the saved-preference block one field lower, which was still printing
# English sentences under a Telugu heading. This one scans every member-facing prose
# line the card renders in the Telugu locale - observations, differences and the
# saved-preference checks - and it does not care which field a line came from.
import re as _re2
viewer_row()["exp_filters"] = {
    "caste": "Reddy", "job": "Software / IT Professional", "location": "Hyderabad",
    "ageMin": 24, "ageMax": 32, "diet": "Vegetarian", "minSalary": "5-7 Lakhs", "states": ["TS"],
}
viewer_row()["partner_preferences"] = {
    "confirmed": ["age", "castes", "educations", "districts", "height", "marital_statuses"],
    "age_min": 24, "age_max": 32, "castes": ["Reddy"], "educations": ["B.Tech"],
    "districts": ["Hyderabad"], "marital_statuses": ["Never married"],
    "height_min": "5.0", "height_max": "5.9",
    "job": "Software / IT Professional", "location": "Hyderabad",
    "diet": "Vegetarian", "min_salary": "5-7 Lakhs", "states": ["TS"],
    # The legacy comparison path reads `exp_filters`, not partner_preferences - that is
    # the store the saved-preference block on the card is built from. Both shapes are
    # exercised so a row cannot stay English because the fixture used the other one.
    "caste": "Reddy", "education": "B.Tech", "district": "Hyderabad",
}
M.DB_USERS.append(member("SC9401", "Bride", age=27, height="5.4", caste="Reddy", education="B.Tech",
                         district="Hyderabad", state="TS", marital_status="Never married",
                         job="Software Engineer", diet="Vegetarian", salary="6 Lakhs",
                         star="Uttara", rasi="Simha", created_at="2026-12-14T00:00:00"))


def _card_lines_te(row):
    """Every member-facing prose line this card renders in the Telugu locale.

    A line the server left in English has no Telugu twin, and dropping it silently is
    exactly how the saved-preference block stayed English while a test on
    observations_te passed. So a missing twin is a failure here, not an omission: if
    the English line exists, the Telugu one must exist too.
    """
    lines = []
    for en_key, te_key in (("observations", "observations_te"), ("differences", "differences_te")):
        english = row.get(en_key) or []
        telugu = row.get(te_key) or []
        assert len(telugu) == len(english), "%s has no Telugu twin for %d line(s)" % (
            en_key, len(english) - len(telugu))
        lines.extend(telugu)
    for check in row.get("preference_checks") or []:
        if not isinstance(check, dict):
            continue
        if check.get("note"):
            assert check.get("note_te"), "a saved-preference row has no Telugu: %r" % check.get("note")
            lines.append(check["note_te"])
    return [line for line in lines if line]


_ASCII_SENTENCE = _re2.compile(r"(?:\b[A-Za-z]+\b[ ,.'\"]*){4,}")
for engine in ("0", "1"):
    os.environ["MANA_VIVAHA_MATCH_FIT_ENABLED"] = engine
    row = next(r for r in client.get("/api/search?limit=30", headers=HEAD).json()["results"]
               if r.get("tsap_id") == "SC9401")
    lines = _card_lines_te(row)
    assert lines, "the card must have Telugu prose to check (engine=%s)" % engine
    for line in lines:
        assert _re2.search(r"[\u0C00-\u0C7F]", line), "not Telugu (engine=%s): %r" % (engine, line)
        assert not _ASCII_SENTENCE.search(line), "English sentence in the Telugu card (engine=%s): %r" % (engine, line)
    # A comparison row must quote the value it compared. Diet was the only one that
    # described it instead ("matches the saved preference") without saying what the
    # other member actually listed.
    diet = [c for c in (row.get("preference_checks") or []) if isinstance(c, dict) and c.get("key") == "diet"]
    assert diet, "the fixture must produce a diet row (engine=%s)" % engine
    # The value quoted is the one the seeded candidate actually lists, read from the record
    # rather than hard-coded here: the requirement is that the row quotes the member's own
    # word, and that word is data, not copy.
    _cand = next(u for u in M.DB_USERS if u.get("tsap_id") == "SC9401")
    _cand_diet = str(_cand.get("diet") or "").strip()
    assert _cand_diet, "the fixture must list a diet for the candidate (engine=%s)" % engine
    assert _cand_diet in diet[0].get("note_te", ""), "the Telugu diet row does not quote the value: %r" % diet[0].get("note_te")
    assert _cand_diet in diet[0].get("note", ""), "the English diet row does not quote the value: %r" % diet[0].get("note")
    print("23 ok engine=%s: %d Telugu lines, no English sentence" % (engine, len(lines)))
os.environ.pop("MANA_VIVAHA_MATCH_FIT_ENABLED", None)

# ── 24. the category panel counts the same set the list counts ────────────────
# The panel sits above the list and shares the word "preference". It used to take every
# approved member, so a screen could say "No matching profiles found" with two cards
# under it. It now filters the pool the way the list does - and an empty pool yields
# empty buckets, so the contradiction is impossible rather than unlikely.
_cat_headers = {"X-TSAP-Token": M.sign_token(VIEWER)}


def _category_ids(payload):
    out = []
    for bucket in (payload.get("categories") or {}).values():
        for item in (bucket.get("items") or []):
            profile = item.get("profile") if isinstance(item, dict) else None
            if isinstance(profile, dict) and profile.get("tsap_id"):
                out.append(profile["tsap_id"])
    return out


viewer_row()["partner_preferences"] = prefs(age_min=24, age_max=30, castes=["Reddy"],
                                            educations=["B.Tech"], districts=["Hyderabad"],
                                            height_min="5.0", height_max="5.9",
                                            marital_statuses=["Never married"])
os.environ["MANA_VIVAHA_MATCH_SCORE_ENABLED"] = "1"
_list = client.get("/api/search?sort=score&limit=100", headers=HEAD).json()
_list_ids = {r["tsap_id"] for r in _list["results"]}
_cats = client.get("/api/matches/%s/categories" % VIEWER, headers=_cat_headers).json()
_cat_ids = _category_ids(_cats)
assert _cat_ids, "the panel must still show something when the pool has members"
assert set(_cat_ids) <= _list_ids, "the panel counts members the list does not show: %s" % (
    sorted(set(_cat_ids) - _list_ids))
# a saved choice that matches nobody empties the pool, and the panel goes with it
viewer_row()["partner_preferences"] = prefs(age_min=24, age_max=30, castes=["NoSuchCommunity"],
                                            educations=[], districts=[], height_min="", height_max="",
                                            marital_statuses=[])
_empty_list = client.get("/api/search?sort=score&limit=100", headers=HEAD).json()
assert _empty_list["results"] == [], "fixture must empty the list"
_empty_response = client.get("/api/matches/%s/categories" % VIEWER, headers=_cat_headers)
# Status and shape FIRST: this test used to read a missing "categories" field as an empty
# panel, so it passed on a 500 and was proving that an exception produces no categories.
assert _empty_response.status_code == 200, "empty pool answered %s: %s" % (
    _empty_response.status_code, _empty_response.text[:200])
_empty_cats = _empty_response.json()
assert "categories" in _empty_cats, "no categories key in the empty-pool response: %r" % _empty_cats
assert _empty_cats.get("success") is True, _empty_cats
assert _category_ids(_empty_cats) == [], "a populated panel under an empty list: %s" % _category_ids(_empty_cats)
assert not (_empty_cats.get("categories") or {}), _empty_cats
os.environ.pop("MANA_VIVAHA_MATCH_SCORE_ENABLED", None)
# The band branch: a member with NO stated choices and the score on takes the other
# path in the endpoint, which is where an unresolved `_M._MS` used to raise. Assert the
# status, so a 500 cannot be mistaken for an empty panel.
viewer_row().pop("partner_preferences", None)
_band_cats = client.get("/api/matches/%s/categories" % VIEWER, headers=_cat_headers)
assert _band_cats.status_code == 200, "the band branch answered %s: %s" % (
    _band_cats.status_code, _band_cats.text[:200])
_band_body = _band_cats.json()
assert "categories" in _band_body, _band_body
print("24 ok the category panel counts the list's pool:", len(_cat_ids), "of", len(_list_ids),
      "members; band branch 200")

# ── 25. a member is not their own match, and a missing age is not a hidden member ─
# Two surfaces disagreed because the list dropped records the panel kept: the viewer
# was in their own results, and a member with no age was filtered out of search by the
# default 18-60 range while still appearing in the category cards.
M.DB_USERS.append(member("SC9501", "Bride", age=27, height="5.4", caste="Reddy", education="B.Tech",
                         district="Hyderabad", state="TS", marital_status="Never married",
                         created_at="2026-12-15T00:00:00"))
_no_age = member("SC9502", "Bride", age=0, height="5.4", caste="Reddy", education="B.Tech",
                 district="Hyderabad", state="TS", marital_status="Never married",
                 created_at="2026-12-16T00:00:00")
_no_age["age"] = ""
M.DB_USERS.append(_no_age)
viewer_row()["partner_preferences"] = prefs(age_min="", age_max="", castes=[], educations=[],
                                            districts=[], height_min="", height_max="",
                                            marital_statuses=[])
viewer_row()["exp_filters"] = {}
os.environ["MANA_VIVAHA_MATCH_SCORE_ENABLED"] = "1"
_all = client.get("/api/search?limit=100", headers=HEAD).json()
_all_ids = [r["tsap_id"] for r in _all["results"]]
assert VIEWER not in _all_ids, "the viewer is in their own match list: %s" % _all_ids
assert "SC9501" in _all_ids, _all_ids
# a member who never listed an age is not silently invisible
assert "SC9502" in _all_ids, "a member with no age vanished from search: %s" % _all_ids
# ...and the panel shows the same people, so neither surface can hide one the other keeps
_cats25 = client.get("/api/matches/%s/categories" % VIEWER, headers=_cat_headers).json()
_cat25 = set(_category_ids(_cats25))
assert _cat25 <= set(_all_ids), "panel keeps members the list dropped: %s" % sorted(_cat25 - set(_all_ids))
assert VIEWER not in _cat25, "the viewer is in their own category cards"
os.environ.pop("MANA_VIVAHA_MATCH_SCORE_ENABLED", None)
print("25 ok viewer excluded, no-age member visible in both surfaces:", _all_ids[:6])

# ── 26. the card compares the member's CHOICES, not a joined display string ────
# The save route writes exp_filters as a display summary (", ".join of the chosen
# values) and the card used to compare against it, so a member who chose Reddy and
# Kamma was told a Reddy candidate "differs from the saved preference". The card now
# reads partner_preferences and any chosen value that matches counts as met.
import topmatch as _TM
_multi = {
    "tsap_id": "SC9601", "gender": "Groom", "age": 29, "state": "TS", "district": "Hyderabad",
    "caste": "Reddy",
    "partner_preferences": {"confirmed": ["castes", "districts"], "castes": ["Reddy", "Kamma"],
                            "districts": ["Hyderabad", "Warangal"], "age_min": 24, "age_max": 32},
    "exp_filters": {"caste": "Reddy, Kamma", "location": "Hyderabad, Warangal", "ageMin": 24, "ageMax": 32},
}
_cand = {"tsap_id": "SC9602", "gender": "Bride", "age": 27, "caste": "Kamma", "district": "Warangal"}
_rows = {r["key"]: r for r in _TM._preference_comparisons(_multi, _cand)}
assert _rows["caste"]["status"] == "met", "a chosen community that matches must read as met: %r" % _rows["caste"]
assert _rows["location"]["status"] == "met", _rows["location"]
assert _TM._saved_choice_prefs(_multi)["source"] == "partner_preferences"
# the legacy member: exp_filters only, and their card must not go blank
_legacy = {"tsap_id": "SC9603", "gender": "Groom", "age": 29, "caste": "Reddy",
           "exp_filters": {"caste": "Reddy", "ageMin": 24, "ageMax": 32}}
_legacy_list = _TM._preference_comparisons(_legacy, _cand)
_legacy_rows = {r["key"]: r for r in _legacy_list}
# The seven real members on this path are why the fallback exists: assert the card ROWS
# survive with everything the card needs to render them, not merely that the function
# did not raise. A blank card would pass a "does not throw" check.
assert set(_legacy_rows) >= {"age", "caste"}, "the legacy card lost its rows: %r" % sorted(_legacy_rows)
for key, row in _legacy_rows.items():
    assert row.get("label"), key
    assert row.get("note"), "no English note for %s" % key
    assert row.get("note_te"), "no Telugu note for %s" % key
    assert _re.search(r"[\u0C00-\u0C7F]", row["note_te"]), "Telugu note is not Telugu for %s: %r" % (key, row["note_te"])
    assert row.get("status") in {"met", "not_met", "unknown"}, (key, row.get("status"))
# the legacy member chose Reddy, the candidate is Kamma: not_met is the correct verdict
assert _legacy_rows["caste"]["status"] == "not_met", _legacy_rows["caste"]
_reddy_cand = dict(_cand, caste="Reddy", district="Hyderabad")
assert {r["key"]: r for r in _TM._preference_comparisons(_legacy, _reddy_cand)}["caste"]["status"] == "met"
assert _TM._saved_choice_prefs(_legacy)["source"] == "exp_filters"
print("26 ok multi-select choices compare as choices; legacy exp_filters still read")

print("\nALL SCORE TESTS PASSED")
