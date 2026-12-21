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
export type MemberVisibility = "visible" | "hidden" | "pending" | "rejected";

const HIDDEN_STATUSES = ["deleted", "married_fixed", "hidden", "inactive"];

export function memberVisibility(profile: Record<string, unknown> | null | undefined): MemberVisibility {
  const status = String(profile?.status ?? "").trim().toLowerCase();
  const visibility = String(profile?.profile_visibility ?? "").trim().toLowerCase();

  if (status === "rejected") return "rejected";
  if (status === "pending" || visibility === "pending_review") return "pending";
  if (HIDDEN_STATUSES.includes(status) || profile?.is_active === false) return "hidden";
  // No status at all and not approved: this record predates the status key (or
  // was written by a path that does not set it). Not visible in search, waiting
  // for review - which is the state every new member is in.
  if (!status && profile?.is_approved === false) return "pending";
  return "visible";
}
