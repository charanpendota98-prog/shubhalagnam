"""Every staff view that reads the member store is classified, and says so in one place.

The closed-member rule used to be applied per route, and the photo queue grew its own
narrower copy of the predicate as a result. This test is the enforcement point that
replaces "remember to add the check": it enumerates every GET under /api/admin,
/api/control, /api/trust and /api/moderation whose body reads DB_USERS, and requires each
one to be in the policy table below. A new route that reads members fails this test until
somebody classifies it, which is the moment the question gets answered rather than the
moment it gets forgotten.

Policies:
  serialiser      the route builds its rows through staff_member_row / staff_member_list
  predicate:<f>   the route answers a different question through the named predicate
  aggregate       counts members, no per-row state (closed records are included on purpose)
  reference       a row that points at a member but is not the member record
  record          one member's own record or trail, shown deliberately
  closed-list     the closed records themselves are the subject
  dump            a restore artifact carrying raw records

This is a source-level test on purpose: it must not need a database, a store or an app
import to say whether a route is classified.
"""
from __future__ import annotations

import re
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "main.py"

POLICY = {
    # rows built through the serialiser
    "/api/control/profile-queue": "serialiser",
    "/api/control/directory": "serialiser",
    "/api/admin/profiles": "serialiser",
    "/api/admin/export/users.csv": "serialiser",
    # a different question, answered by a named predicate
    "/api/control/matchmaker/{profile_id}": "predicate:_is_approved_profile",
    "/api/admin/daily-matches/candidates": "predicate:_is_approved_profile",
    "/api/admin/showcase/candidates": "predicate:_is_approved_profile",
    "/api/admin/match-send/{buyer_id}": "predicate:_is_approved_profile",
    "/api/control/high-intent-leads": "predicate:is_call_sheet_member",
    "/api/control/demand-matrix": "predicate:is_marketplace_demand",
    "/api/admin/photos/pending": "predicate:_photo_review_departed",
    "/api/admin/photos/{tsap_id}/content": "predicate:_photo_review_departed",
    "/api/control/reports": "predicate:member_state",
    "/api/moderation/queue": "predicate:member_state",
    # counts: closed records are included, and that is the aggregate's own question
    "/api/control/summary": "aggregate",
    "/api/control/operations": "aggregate",
    "/api/control/analytics": "aggregate",
    "/api/control/castes": "aggregate",
    "/api/admin/abuse": "aggregate",
    "/api/admin/astro/stats": "aggregate",
    "/api/admin/retention/preview": "aggregate",
    # rows that point at a member but are not the member record
    "/api/admin/payouts": "reference",
    "/api/control/payouts/queue": "reference",
    "/api/admin/referrals/ledger": "reference",
    "/api/admin/referrals/report": "reference",
    "/api/control/referral/bans": "reference",
    "/api/control/referral/config": "reference",
    # one record or trail, shown deliberately
    "/api/admin/erasures/{tsap_id}": "record",
    # the closed records are the subject
    "/api/admin/erasures": "closed-list",
    # restore artifact
    "/api/admin/backup/export": "dump",
}

ROUTE = re.compile(r'@app\.(get)\("([^"]+)"\)\s*\n(?:@[^\n]*\n)*def (\w+)')


def _member_routes():
    src = MAIN.read_text()
    matches = list(ROUTE.finditer(src))
    found = {}
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(src)
        path = m.group(2)
        body = src[m.start():end]
        if not any(part in path for part in ("/admin", "/control", "/trust", "/moderation")):
            continue
        if "DB_USERS" not in body:
            continue
        found[path] = body
    return found


def test_every_member_reading_staff_route_is_classified():
    found = _member_routes()
    unclassified = sorted(set(found) - set(POLICY))
    stale = sorted(set(POLICY) - set(found))
    assert not unclassified, (
        "these staff routes read the member store and are not classified in POLICY: %s. "
        "Decide whether the route excludes closed records, labels them, or answers a "
        "different question, then add it here." % unclassified)
    assert not stale, "POLICY names routes that no longer read the member store: %s" % stale


def test_the_serialiser_routes_actually_use_the_serialiser():
    found = _member_routes()
    offenders = [path for path, policy in POLICY.items()
                 if policy == "serialiser"
                 and "staff_member_row" not in found[path] and "staff_member_list" not in found[path]]
    assert not offenders, "classified as serialiser but builds its own row: %s" % offenders


def test_the_predicate_routes_reference_their_predicate():
    found = _member_routes()
    offenders = []
    for path, policy in POLICY.items():
        if not policy.startswith("predicate:"):
            continue
        name = policy.split(":", 1)[1]
        if name not in found[path]:
            offenders.append((path, name))
    assert not offenders, "classified with a predicate the body does not use: %s" % offenders


def test_no_staff_route_builds_its_own_member_state_pair():
    """member_state() is called through the serialiser, not beside it."""
    found = _member_routes()
    offenders = []
    for path, body in found.items():
        if POLICY.get(path) != "serialiser":
            continue
        # A serialiser route may call member_state() nowhere: the pair comes from the row.
        if re.search(r'"member_state":\s*member_state\(', body):
            offenders.append(path)
    assert not offenders, (
        "these routes build the state pair beside the serialiser, which is how two answers "
        "drift: %s" % offenders)
