/**
 * The name a profile page shows for the member it is about.
 *
 * Extracted from ProfileView so the rule can be tested without a browser: the printed
 * biodata, the tab title and the page all need the same answer, and each used to spell
 * the fallback out inline. A caller keeps its own fallback - the biodata falls back to
 * the Profile ID, the tab title to "Member profile" - and this returns the member's
 * stored name, trimmed, or empty.
 */
export function profileName(profile) {
  const p = profile || {};
  return String(p.full_name ?? "").trim();
}
