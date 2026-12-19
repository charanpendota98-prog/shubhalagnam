# Post-deploy check: the caste-hub count

Run this on the first sweep after the build carrying `/internal/community-snapshot` goes
live. Four commands, each with the output that means PASS. Nothing here needs a member
session and nothing here writes anything.

Set the host once:

```sh
H=https://manavivaha.in
```

## 1. The edge answers with its own 404, not the backend

```sh
curl -s -o /tmp/edge.html -w '%{http_code} %{size_download}\n' \
  "$H/internal/community-snapshot?caste=Kapu&gender=Bride&cb=$(date +%s)"
grep -c '<!DOCTYPE html>' /tmp/edge.html
```

PASS: `404`, a body size in the tens of thousands, and `grep` prints `1` — the app's own
not-found page, i.e. Next answered and the backend was never reached.
FAIL: `200` with JSON. A rewrite prefix is covering `/internal`; revert the release.

## 2. The backend port is not published

```sh
curl -s -m 5 -o /dev/null -w '%{http_code} %{exitcode}\n' "http://manavivaha.in:8000/internal/community-snapshot"
```

PASS: `000 7` — no HTTP status, curl exit 7, connection refused.
FAIL: any status. The backend is reachable from outside; revert the release.

## 3. Which count policy the box is in

```sh
curl -s "$H/api/facets?gender=Bride&cb=$(date +%s)" | grep -o '"signin_required":true' | wc -l
```

`1` means public member counts are withheld (`PUBLIC_MEMBER_COUNTS` unset), which is the
production state today. `0` means counts are published.

## 4. The hub renders the sentence the policy allows

Three sentences exist, and which one is correct depends on the count and the policy:

| true count | policy | the hub must render |
| --- | --- | --- |
| zero | either | the zero sentence: no approved profile is recorded here |
| above zero | withheld | the fallback: the count is not available right now |
| above zero | published | the count |

```sh
curl -s "$H/castes/kapu-bride?cb=$(date +%s)" > /tmp/hub.html
grep -c 'ఆమోదించిన ప్రొఫైల్ నమోదు లేదు' /tmp/hub.html              # zero sentence
grep -c 'ప్రస్తుత లెక్క ఇప్పుడు అందుబాటులో లేదు' /tmp/hub.html        # fallback
```

On today's box (policy withheld, and every community's count is zero): PASS is zero sentence
`1`, fallback `0`. A fallback of `1` here means the page is telling visitors it does not know
a count it knows to be zero - that is the regression to catch, and it would mean the
withholding decision moved into the route instead of staying with the copy.

Once a community actually has approved members, with the policy still withheld: PASS is zero
sentence `0`, fallback `1`, and no number anywhere in the block.

## What this does not cover

- A community that actually has members: production has no approved profiles, so the
  populated state cannot be observed here.
- The page's own p50/p95 under a crawl. That needs a burst, measured separately.
- Whether a second front-end replica shares the limiter bucket. Not visible from outside.
