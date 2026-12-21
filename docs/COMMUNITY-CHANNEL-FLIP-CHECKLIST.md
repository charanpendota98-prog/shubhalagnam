# Community channel posting: flip checklist

For the day the consent-gated Telegram posting goes live. Nothing in this
feature can post a member's profile until every step below is done in order, and
the whole thing can be switched off in one step at the end.

Branch: `feat/community-channel-consent`, off main 67ba827. Patch and bundle are
with the deploy-prep agent. Deploy it with the flag off, as shipped.

---

## 0. What ships switched off

| Switch | Default | What it does |
|---|---|---|
| `COMMUNITY_CHANNEL_POSTING` | `false` | Opens the profile-post queue at all. Off means nothing is routed, queued or logged. |
| `PUBLISH_DRY_RUN` | `true` | The queue runs and writes the exact payload, and sends nothing. |
| `COMMUNITY_CHANNEL_HIGHLIGHT` | `false` | Paid highlight / re-post. Also needs a live gateway, so it cannot post today. |
| `PAYMENT_GATEWAY_LIVE` | `false` | There is no approved gateway for this merchant. Leave false. |

`AUTO_POST_ON_APPROVAL` is the older switch that queues a post automatically when
a profile is approved. It still works, but it is not needed for the pilot: the
manual admin trigger `POST /api/publish/now/{tsap_id}` runs the same gated path
on demand, and automatic approval posting also needs `COMMUNITY_CHANNEL_POSTING`
plus that member's consent before it does anything.

Two separate gates decide whether one profile is posted:

1. The member's own stored opt-in in `backend/channel_consent.py`. No record,
   no post. A revoked record, no post. No environment variable can supply it.
2. The profile being approved. Consent plus approval, never registration alone.

---

## 1. What Cherry has to provide

Nothing here is something an agent can create on his behalf.

- [ ] **A Telegram bot and its token.** Created by Cherry in @BotFather. The
      token goes into the server environment as `BOT_TOKEN`, never into the repo
      and never into a chat message.
- [ ] **The bot added as an admin of each channel it will post to**, with
      permission to post messages, and post photos if card images are sent.
      A bot that is not an admin fails at send time, one channel at a time.
- [ ] **One chat id per channel**, filled into `backend/community_channels.json`:
      `communities.<key>.chat_id`. Accepted forms are a public `@username` or a
      `-100…` numeric id. Invite links (`t.me/+…`) are not posting ids and are
      rejected by validation.
- [ ] **A decision per community with no channel of its own**: either leave
      `fallback` empty (that community posts nowhere) or name another registry
      key that should receive it. Nothing is inferred from a similar name.
- [ ] **Members who want it must tick the box.** Anyone registered before this
      ships has no consent record and is never posted. They opt in themselves in
      `/me` → Privacy → Community channel posting.

How to get a channel's id: if the channel has a public username, use
`@that_username`. For a private channel, post once in it as the bot and read the
`chat.id` from the bot's `getUpdates`, or forward a channel message to
`@userinfobot`. Confirm the id by sending one test message with the bot before
it goes into the map.

---

## 2. Order to fill things in

Do these in this order. Each step leaves the system safe if you stop there.

1. **Deploy with everything off.** `COMMUNITY_CHANNEL_POSTING=false`,
   `PUBLISH_DRY_RUN=true`. The new route and UI ship, and nothing can post.
2. **Fill one pilot community only** in `backend/community_channels.json`: one
   caste key and one region key, for example `c_reddy_bride` and `ts_bride`.
   Leave every other `chat_id` empty. Empty means no post, not a guess.
3. **Set `BOT_TOKEN`** and make the bot admin in those two channels. Restart the
   API. `GET /api/publish/status` with the admin key should now report
   `telegram.configured: true` and the routing-eligible count should equal the
   number of chat ids you filled.
4. **Turn the queue on but keep the dry run:** `COMMUNITY_CHANNEL_POSTING=true`,
   `PUBLISH_DRY_RUN=true`. Leave `AUTO_POST_ON_APPROVAL` alone. Restart.
5. **Use one internal test profile**, not a member's. Give it a consent record
   with `POST /api/community-channel/consent/<tsap_id>` `{"granted": true}` as
   its owner, approve it, then trigger one post by hand as the operator:
   `POST /api/publish/now/<tsap_id>` with the admin key. That runs the same gate
   and the same queue, without switching on automatic approval posting.
6. **Read the dry-run line before you go further** (section 3).
7. **Send for real, pilot only:** `PUBLISH_DRY_RUN=false`, restart, and run the
   same manual trigger again. Check the channel on a phone.
8. **Check the negative case.** Run the same manual trigger on a profile with no
   consent record and confirm the response says
   `community_channel_consent_missing`, nothing appears in any channel, and no
   dry-run line was written for it.
9. **Only then widen** the map one community at a time, reading the dry-run line
   for each before the real send.

---

## 3. How to confirm a dry-run line before the flag flips

The dry run writes exactly what a live run would send to
`MANA_VIVAHA_CHANNEL_DRYRUN_LOG` (default `backend/channel_dryrun_log.jsonl`),
one JSON line per post:

```json
{"at": "...", "mode": "dry_run", "tsap_id": "TSAP-M-...", "targets": ["@channel_a", "@channel_b"],
 "caption": "...", "photo_attached": false, "consent_version": "community-channel-v1", "delivered": false}
```

Check every line before a real send:

- [ ] `targets` are the channels you filled in, and only those.
- [ ] `caption` names the profile, and carries no phone number and no address.
- [ ] `delivered` is `false`. A dry run never claims delivery.
- [ ] `consent_version` is `community-channel-v1`.
- [ ] The member in `tsap_id` really did opt in. Check
      `GET /api/community-channel/consent/<tsap_id>` as that member.

If a target is wrong, fix `backend/community_channels.json` and restart. The map
is data; there is no code change and no deploy involved.

---

## 4. Turning it off, in one step

Set `COMMUNITY_CHANNEL_POSTING=false` and restart the API.

That is enough on its own: both queue entry points (`publisher.enqueue` and
`publisher.publish_profile`) refuse at the gate before anything is routed or
queued, and the queue is in memory, so a restart also drops anything that was
waiting.

Slower layers, if you want them:

| Layer | Action | Effect |
|---|---|---|
| Queue | `COMMUNITY_CHANNEL_POSTING=false` | Nothing is routed or queued at all |
| Sending | `PUBLISH_DRY_RUN=true` | Queue runs, records payload, sends nothing |
| Telegram | remove the bot as channel admin | The send fails at Telegram |
| One member | member switches off in `/me` → Privacy | That member is blocked immediately, others unaffected |

A member switching off takes effect on the next post, not retroactively on a
message already in a channel. Removing an already-posted message is a manual
Telegram action by whoever administers that channel.

---

## 5. Do not

- Do not post a real member's profile as a test. Use an internal test profile.
- Do not fill a chat id you have not confirmed with a test message.
- Do not put an invite link in `chat_id`; it will be rejected, and a rejected id
  is treated as no channel, so the post silently does not happen.
- Do not enable `AUTO_POST_ON_APPROVAL` on its own and expect posts. It needs
  `COMMUNITY_CHANNEL_POSTING` too, and every member still needs their own
  consent record.
- Do not fill `defaults.fallback` to "make it work". A whole tier falling into
  one channel is a decision Cherry has to make, per community.
- Do not commit `backend/channel_consent.json`, `channel_consent_log.jsonl` or
  `channel_dryrun_log.jsonl`. They hold member consent records and post content
  and are gitignored on purpose.

---

## 6. Telugu copy: words the build rejects

`frontend/scripts/telugu-vocabulary.test.mjs` fails the frontend static gate when
a rejected form appears anywhere in `frontend/src` or `backend`, so a wrong word
stops the build rather than shipping. The decisions live in
`docs/telugu-vocabulary.json`. Write these:

| Concept | Write | Never write |
|---|---|---|
| community | సంఘ | కమ్యూనిటీ |
| review | రివ్యూ | సమీక్ష |
| search | వెతుకుడు | శోధన |
| site | సైట్ | వెబ్‌సైట్ |
| action | చర్య | యాక్షన్ |
| free | ఉచితం | ఫ్రీ |
| verify | వెరిఫై | ధృవీకరణ, ధృవీకరించు |
| check / confirm | సరిచూసుకోండి | ధృవీకరించుకోండి |
| porutham | జాతకం | పోరుతం, పొరుతం |
| shortlist | షార్ట్‌లిస్ట్ | చిన్నజాబితా |
| alerts | అలర్ట్స్ | హెచ్చరికలు |
| interest | ఆసక్తి | ఇంట్రెస్ట్ |
| marital status | వైవాహిక స్థితి | వివాహ స్థితి |
| mobile | ఫోన్ | (no rejected form) |
| portal | పోర్టల్ | (no rejected form) |

This is why the community-channel copy on the register page and in `/me` says
సంఘ ఛానెల్, not కమ్యూనిటీ ఛానెల్.

---

## 7. Where the pieces live

| Piece | Location |
|---|---|
| Consent record (the gate reads this) | `backend/channel_consent.py`, `grant` line 116, `revoke` 139, `is_granted` 189 |
| Registration checkbox and recording | `backend/main.py` line 3611 (field), 4160 to 4168 (recorded after the durable save) |
| Posting gate | `backend/publisher.py` line 147 `_consent_gate`, called from 704 and 820 |
| Operator flag and dry run | `backend/publisher.py` line 254, `_record_dry_run` 201 |
| Community to channel map | `backend/community_channels.json`, `backend/channel_map.py` |
| Fallback in routing | `backend/channels_config.py` lines 448 and 927 |
| Paid highlight stub | `backend/paid_highlight.py`, `request_highlight` 66 |
| Member read and withdraw | `GET`/`POST /api/community-channel/consent/{tsap_id}`, `backend/main.py` 12058 and 12089 |
| Register opt-in box | `frontend/src/app/(telugu)/register/page-client.tsx` 431, rendered 2592 and 3224 |
| Withdraw in account | `frontend/src/app/(telugu)/me/page-client.tsx` 2523, rendered 346 |
| Status an operator can read | `GET /api/publish/status` (admin key), includes the flag, the consent snapshot and the map fill state |

---

## 8. After the first real post

- [ ] The message is in the channel you intended, and in no other.
- [ ] The caption shows first name, age, height, caste, education, job, district,
      state, gothram, star and the profile link. No phone number.
- [ ] `GET /api/publish/status` shows the same flag state you set.
- [ ] A member who has not opted in still has no post, checked with the negative
      case in step 8 above.
- [ ] Write down the time of the first real post and the channel it went to, so
      the next person can tell a test from a live message.

Checked against the branch on 2026-12-17. Re-read it on the day: the line numbers
move when other branches land.
