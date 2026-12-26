/**
 * What a profile is called when it needs a name.
 *
 * Extracted from ProfileView so the rule can be tested without a browser. The hero title
 * and the WhatsApp share line both ask this question, and they used to answer it by
 * spelling `firstName(full_name)` out twice, which is why a nameless profile showed the
 * em dash in both places.
 *
 * `interest.safe_user` fills a missing full_name with an em dash, so the payload's marker
 * for "no value" arrives as a name; it reads as no name here.
 */
const API_EMPTY_FIELD = "—";

/** The member's stored name, trimmed, or empty. */
export function profileDisplayName(profile) {
  const p = profile || {};
  return String(p.full_name ?? "").trim();
}
