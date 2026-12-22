---
name: mv-family-and-guardian
description: Work with a relative helping on a profile, and record the design constraints for the guardian capability the site does not have yet. Use when touching family collaboration, the "registering for someone else" path, or any request to let a parent manage a member's account.
---

# mv-family-and-guardian

Two different things live under this name. One exists and is bounded. The other does not
exist, and this skill records the constraints so nobody builds it by accident.

## 1. What exists: family collaboration

`backend/ecosystem3.py`: `invite_family_member`, `accept_family_invite`,
`suggest_match_for_family`, `family_hub_snapshot`.

- The profile owner invites. The relative accepts with a code that expires in 7 days.
- At most 5 active collaborators per profile.
- Permissions are explicit: `can_shortlist`, `can_suggest`, `can_draft_preferences`.
- `can_unlock_contacts` and `can_delete_account` are **strictly owner-only**, hard-coded
  false in the invite, not a setting anyone can flip.
- A suggested match is a suggestion: `member_decision` starts `pending`. The member
  decides. A relative's opinion never sends an interest.
- Every invite, acceptance, suggestion and permission change writes to
  `family_activity`. The hub shows that log; it is the only account of who did what.

## 2. What exists: registering for someone else

`profile_for` on the registration payload says who the profile is for. Registration
requires an explicit consent checkbox, in both languages:

> "I confirm that the person represented by this profile has given permission for this
> photo to be submitted. If registering for someone else, obtain their consent first."

The consent is a statement by the person filling the form. It is not proof of the
represented person's consent, and the site does not verify it. Say that plainly if
anyone asks what the checkbox proves.

## 3. What does not exist, and must not be implied

- No guardian account, no login as the member, no delegated control of contact details,
  photos, interests or deletion.
- No minor path: date of birth is validated to 18+ (21+ where the site applies it), and
  there is no guardian-consent flow for anyone younger.
- No second owner. A collaborator is a bounded viewer with named permissions, never a
  second identity for the profile.
- The guardian invite feature is an open ask with the owner, not a shipped capability.
  Do not describe it as available.

## 4. Constraints any future guardian work must keep

1. **One account owns the profile.** Contact unlock and deletion stay owner-only.
2. **Consent belongs to the represented person**, and a relative's assertion is
   recorded as an assertion, not as verification.
3. **No shared credentials.** A guardian gets a grant on their own account, never the
   member's login.
4. **The member can revoke.** Every permission must be revocable, and revocation takes
   effect on the next read, not on the next restart.
5. **DPDP rights stay with the member**: export and erasure are the member's, and a
   collaborator cannot exercise them.
6. **The activity log names the actor.** An action a relative took must never read as
   the member's own.

## 5. Proof that closes the work

- For collaboration: invite, accept, expiry, the 5-collaborator cap, a refused contact
  unlock, and a suggestion still `pending` until the member decides.
- For the consent text: the exact sentence on the rendered registration screen, in both
  languages, at 390 and 1280.
- For anything not built: the words "does not exist yet", with the file you checked.

## Mistakes this exists to prevent

- A relative quietly gaining contact access or deletion.
- "Guardian mode" written into copy before it is built.
- A consent checkbox treated as verified consent.
- A collaborator's action attributed to the member.
