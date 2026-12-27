/**
 * The name a profile page shows for the member it is about.
 *
 * Extracted from ProfileView so the rule can be tested without a browser: the printed
 * biodata, the tab title and the page all need the same answer, and each used to spell
 * the fallback out inline. A caller keeps its own fallback - the biodata falls back to
 * the Profile ID, the tab title to "Member profile" - and this returns the member's
 * stored name, trimmed, or empty.
 *
 * `interest.safe_user` fills full_name with an em dash when the record has no such key,
 * so a legacy record with no stored name arrives as a name of "—". That is a non-empty
 * string, and it beat every fallback on this page: the printed biodata put a dash where
 * the Profile ID belongs and the tab title put one where "Member profile" belongs. The
 * dash is the payload's way of saying empty, not a name, so it reads as empty here. The
 * biodata mapper applies the same rule to every field it maps.
 */
const API_EMPTY_FIELD = "—";

export function profileName(profile) {
  const p = profile || {};
  const name = String(p.full_name ?? "").trim();
  return name === API_EMPTY_FIELD ? "" : name;
}
