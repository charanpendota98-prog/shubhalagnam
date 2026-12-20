/**
 * One derivation of "what can this member expect to see about their own profile",
 * so the badge, the digest line and the controls cannot disagree.
 *
 * Why this exists: #533 added a pending badge that read `status === "pending"`,
 * but a freshly registered member's own profile payload had no `status` key at
 * all - registration never wrote one - so the pending branch was unreachable and
 * every new member was told "Profile visible in search" while waiting for
 * approval. A second surface (the visit digest) folded "rejected" into "pending"
 * and told a rejected member their profile was in review.
 */
export type MemberVisibility = "visible" | "hidden" | "pending" | "rejected" | "draft";

const HIDDEN_STATUSES = ["deleted", "married_fixed", "hidden", "inactive"];

export function memberVisibility(profile: Record<string, unknown> | null | undefined): MemberVisibility {
  const status = String(profile?.status ?? "").trim().toLowerCase();
  const visibility = String(profile?.profile_visibility ?? "").trim().toLowerCase();
  const reviewState = String(profile?.review_state ?? "").trim().toLowerCase();

  if (status === "rejected") return "rejected";
  if (HIDDEN_STATUSES.includes(status) || profile?.is_active === false) return "hidden";
  // Approved is the only thing that makes a profile findable, and the boolean is the only
  // approval signal: a status string is a second route to the same claim, and two routes to one
  // claim is how they eventually disagree. If `status` ever says approved while `is_approved`
  // says otherwise, the boolean wins and the member is not told their profile is public.
  if (profile?.is_approved === true) return "visible";
  // Submitted and waiting for a person, or restored into the review queue.
  if (reviewState === "submitted" || visibility === "pending_review") return "pending";
  // Everything else is a draft: registered, not submitted, not visible. A new
  // member is in this state, and telling them "in review" claimed a submission
  // that registration never makes. This is also the fallthrough: a visibility
  // claim must never fail open, so an unknown record is a draft, not visible.
  return "draft";
}
